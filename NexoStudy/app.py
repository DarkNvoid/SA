import os
from datetime import date
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, abort
from werkzeug.security import generate_password_hash, check_password_hash
from database import conectar
from models import Estudante, Simulado, Questao, Resposta
from algoritmo import PlanoEstudo
app=Flask(__name__)
app.secret_key=os.getenv('SECRET_KEY') or os.urandom(32)
def protegido(f):
    @wraps(f)
    def wrapper(*a,**k):
        if 'usuario' not in session: return redirect(url_for('login'))
        return f(*a,**k)
    return wrapper
def aluno(): return Estudante(session['usuario'],session['nome'],session['email'])
@app.route('/cadastro',methods=['GET','POST'])
def cadastro():
    if request.method=='POST':
        f=request.form
        with conectar() as db:
            c=db.cursor(dictionary=True)
            c.execute('SELECT id_usuario FROM usuario WHERE email=%s',(f['email'],))
            if c.fetchone(): flash('E-mail já cadastrado.'); return redirect(url_for('cadastro'))
            c.execute('INSERT INTO usuario(nome,email,senha,data_de_nascimento) VALUES(%s,%s,%s,%s)',(f['nome'],f['email'],generate_password_hash(f['senha']),f['nascimento']))
            db.commit()
        return redirect(url_for('login'))
    return render_template('auth.html',cadastro=True)
@app.route('/login',methods=['GET','POST'])
def login():
    if request.method=='POST':
        with conectar() as db:
            c=db.cursor(dictionary=True); c.execute('SELECT * FROM usuario WHERE email=%s',(request.form['email'],)); u=c.fetchone()
        if u and check_password_hash(u['senha'],request.form['senha']):
            session.clear(); session.update(usuario=u['id_usuario'],nome=u['nome'],email=u['email']); return redirect(url_for('dashboard'))
        flash('E-mail ou senha incorretos.')
    return render_template('auth.html',cadastro=False)
@app.post('/sair')
def sair():
    session.clear(); return redirect(url_for('login'))
@app.get('/')
@protegido
def dashboard():
    with conectar() as db:
        c=db.cursor(dictionary=True)
        c.execute('SELECT d.*,a.descricao FROM disciplina d JOIN assunto a USING(id_disciplina) ORDER BY d.nome,a.id_assunto'); disciplinas=c.fetchall()
        c.execute('SELECT o.*,p.nome FROM objetivo o JOIN prova p USING(id_prova) WHERE o.id_usuario=%s ORDER BY o.id_objetivo DESC',(aluno().id,)); objetivos=c.fetchall()
        c.execute('SELECT t.*,p.nome FROM tentativa t JOIN simulado s USING(id_simulado) JOIN objetivo o USING(id_objetivo) JOIN prova p USING(id_prova) WHERE s.id_usuario=%s ORDER BY t.id_tentativa DESC',(aluno().id,)); tentativas=c.fetchall()
    materias={}
    for d in disciplinas:
        materias.setdefault(d['id_disciplina'],{'nome':d['nome'],'assuntos':[]})['assuntos'].append(d['descricao'])
    return render_template('dashboard.html',materias=materias,objetivos=objetivos,tentativas=tentativas,hoje=date.today())
@app.post('/objetivo')
@protegido
def objetivo():
    f=request.form
    try:
        meta=date.fromisoformat(f['meta']); ids=sorted(set(int(i) for i in f.getlist('materias')))
    except (ValueError,KeyError): abort(400)
    if not ids or meta<date.today() or not f.get('objetivo','').strip():
        flash('Escolha matérias, informe um objetivo e uma data válida.'); return redirect(url_for('dashboard'))
    with conectar() as db:
        c=db.cursor(dictionary=True)
        c.execute('SELECT id_disciplina FROM disciplina'); valid={d['id_disciplina'] for d in c.fetchall()}
        if not set(ids)<=valid: abort(400)
        c.execute('INSERT INTO prova(nome,instituicao,data_prova) VALUES(%s,%s,%s)',(f['objetivo'][:150],'Estudo escolar',meta)); pid=c.lastrowid
        c.executemany('INSERT INTO prova_disciplina VALUES(%s,%s)',[(pid,i) for i in ids])
        c.execute('INSERT INTO objetivo(id_usuario,id_prova,data_meta) VALUES(%s,%s,%s)',(aluno().id,pid,meta)); oid=c.lastrowid
        c.execute('INSERT INTO preparacao(id_usuario,id_prova,data_inicio,objetivo,status) VALUES(%s,%s,CURDATE(),%s,%s)',(aluno().id,pid,f['objetivo'][:255],'Em andamento')); db.commit()
    return iniciar(oid)
@app.post('/simulado/novo/<int:oid>')
@protegido
def novo(oid):
    return iniciar(oid)
def iniciar(oid):
    with conectar() as db:
        c=db.cursor(dictionary=True); c.execute('SELECT * FROM objetivo WHERE id_objetivo=%s AND id_usuario=%s AND data_meta>=CURDATE()',(oid,aluno().id)); o=c.fetchone()
        if not o: abort(404)
        c.execute('SELECT q.id_questao,q.id_assunto FROM questao q JOIN assunto a USING(id_assunto) JOIN prova_disciplina pd USING(id_disciplina) WHERE pd.id_prova=%s',(o['id_prova'],)); qs=c.fetchall()
        if not qs: flash('Não há questões para esta prova.'); return redirect(url_for('dashboard'))
        import random
        grupos={}
        for q in qs: grupos.setdefault(q['id_assunto'],[]).append(q)
        qs=[q for grupo in grupos.values() for q in random.sample(grupo,min(3,len(grupo)))]
        sid=aluno().realizarSimulado(c,oid)
        c.executemany('INSERT INTO simulado_questao VALUES(%s,%s)',[(sid,q['id_questao']) for q in qs]); db.commit()
    return redirect(url_for('simulado',sid=sid))
@app.route('/simulado/<int:sid>',methods=['GET','POST'])
@protegido
def simulado(sid):
    with conectar() as db:
        c=db.cursor(dictionary=True); c.execute('SELECT s.*,o.data_meta FROM simulado s JOIN objetivo o USING(id_objetivo) WHERE s.id_simulado=%s AND s.id_usuario=%s',(sid,aluno().id)); s=c.fetchone()
        if not s: abort(404)
        c.execute('SELECT q.*,d.nome AS materia,a.descricao FROM questao q JOIN assunto a USING(id_assunto) JOIN disciplina d USING(id_disciplina) JOIN simulado_questao sq USING(id_questao) WHERE sq.id_simulado=%s ORDER BY q.id_questao',(sid,)); qs=c.fetchall()
        for q in qs:
            c.execute('SELECT * FROM alternativa WHERE id_questao=%s ORDER BY id_alternativa',(q['id_questao'],)); q['alternativas']=c.fetchall()
        if request.method=='POST':
            c.execute('SELECT id_simulado FROM simulado WHERE id_simulado=%s FOR UPDATE',(sid,)); c.fetchone()
            c.execute('SELECT id_tentativa FROM tentativa WHERE id_simulado=%s',(sid,)); anterior=c.fetchone()
            if anterior: return redirect(url_for('resultado',tid=anterior['id_tentativa']))
            respostas=[]
            for q in qs:
                escolha=request.form.get(str(q['id_questao']),'')
                alt=next((a for a in q['alternativas'] if str(a['id_alternativa'])==escolha),None)
                correta=next((a for a in q['alternativas'] if a['correta']),None)
                if not alt or not correta: abort(400,'Questão sem resposta válida.')
                obj=Questao(q['id_questao'],q['enunciado'],correta['id_alternativa']); respostas.append(Resposta(obj.id,alt['id_alternativa'],obj.verificarResposta(alt['id_alternativa'])))
            sim=Simulado(sid); nota=sim.calcularResultado(respostas)
            c.execute('INSERT INTO tentativa(id_simulado,data_fim,nota) VALUES(%s,NOW(),%s)',(sid,nota)); tid=c.lastrowid
            for r in respostas: r.registrarResposta(c,tid)
            stats=sim.gerarEstatisticas(c,tid); PlanoEstudo().gerarCronograma(c,aluno().id,tid,s['data_meta'],stats); db.commit()
            return redirect(url_for('resultado',tid=tid))
    return render_template('simulado.html',questoes=qs)
@app.get('/resultado/<int:tid>')
@protegido
def resultado(tid):
    with conectar() as db:
        c=db.cursor(dictionary=True); c.execute('SELECT t.* FROM tentativa t JOIN simulado s USING(id_simulado) WHERE t.id_tentativa=%s AND s.id_usuario=%s',(tid,aluno().id)); t=c.fetchone()
        if not t: abort(404)
        stats=Simulado(t['id_simulado']).gerarEstatisticas(c,tid)
        c.execute('SELECT q.enunciado,al.texto AS escolhida,al.correta,co.texto AS certa FROM resposta r JOIN questao q USING(id_questao) JOIN alternativa al ON al.id_alternativa=r.id_alternativa JOIN alternativa co ON co.id_questao=q.id_questao AND co.correta=1 WHERE r.id_tentativa=%s',(tid,)); revisao=c.fetchall()
    return render_template('resultado.html',t=t,stats=stats,revisao=revisao)
@app.get('/plano')
@protegido
def plano():
    with conectar() as db:
        c=db.cursor(dictionary=True); itens=aluno().vizualizarPlano(c)
    return render_template('plano.html',itens=itens)
@app.post('/plano/<int:pid>/<int:aid>')
@protegido
def concluir(pid,aid):
    with conectar() as db:
        c=db.cursor(); c.execute('UPDATE plano_item i JOIN plano_estudo p USING(id_plano) SET i.status=%s WHERE i.id_plano=%s AND i.id_assunto=%s AND p.id_usuario=%s',('Concluído',pid,aid,aluno().id)); db.commit()
    return redirect(url_for('plano'))
if __name__=='__main__': app.run(host='127.0.0.1',port=5000)
