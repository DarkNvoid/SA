from datetime import date,timedelta
from dataclasses import dataclass
@dataclass
class PlanoEstudo:
    id: int = 0
    semana: str = ''
    horasEstudo: str = ''
    def analisarDesempenho(self,nota,horas):
        return horas+1 if nota<60 else horas
    def gerarCronograma(self,c,usuario,tentativa,meta,estatisticas):
        c.execute('INSERT INTO plano_estudo(id_usuario,id_tentativa,data_fim) VALUES(%s,%s,%s)',(usuario,tentativa,meta))
        self.id=c.lastrowid
        for indice,e in enumerate(sorted(estatisticas,key=lambda x:x['nota'])):
            c.execute('SELECT DISTINCT a.id_assunto FROM resposta r JOIN questao q USING(id_questao) JOIN assunto a USING(id_assunto) WHERE r.id_tentativa=%s AND a.id_disciplina=%s',(tentativa,e['id_disciplina']))
            assuntos=c.fetchall()
            c.execute('SELECT SUM(i.horas_estudo) AS horas FROM plano_item i JOIN assunto a USING(id_assunto) WHERE a.id_disciplina=%s AND i.id_plano=(SELECT MAX(p.id_plano) FROM plano_estudo p JOIN plano_item j USING(id_plano) JOIN assunto b ON b.id_assunto=j.id_assunto JOIN tentativa t ON t.id_tentativa=p.id_tentativa JOIN simulado s ON s.id_simulado=t.id_simulado WHERE p.id_usuario=%s AND p.id_plano<%s AND b.id_disciplina=%s AND s.id_objetivo=(SELECT s2.id_objetivo FROM tentativa t2 JOIN simulado s2 USING(id_simulado) WHERE t2.id_tentativa=%s))',(e['id_disciplina'],usuario,self.id,e['id_disciplina'],tentativa))
            anterior=c.fetchone()['horas']
            horas=self.analisarDesempenho(float(e['nota']),float(anterior) if anterior is not None else 2)
            total=round(horas*100); base,resto=divmod(total,len(assuntos))
            for n,a in enumerate(assuntos):
                c.execute('INSERT IGNORE INTO usuario_assunto VALUES(%s,%s)',(usuario,a['id_assunto']))
                c.execute('INSERT INTO plano_item VALUES(%s,%s,%s,%s,%s)',(self.id,a['id_assunto'],min(meta,date.today()+timedelta(days=indice)), 'Pendente',(base+(n<resto))/100))
        return self.id
