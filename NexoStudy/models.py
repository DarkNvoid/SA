from dataclasses import dataclass
@dataclass
class Questao:
    id: int
    enunciado: str
    respostaCorreta: int
    def verificarResposta(self, alternativa):
        return self.respostaCorreta == alternativa
@dataclass
class Resposta:
    id: int
    respostaAluno: int
    acertou: bool
    def registrarResposta(self, cursor, tentativa):
        cursor.execute('INSERT INTO resposta VALUES (%s,%s,%s)',(tentativa,self.id,self.respostaAluno))
@dataclass
class Materia:
    id: int
    nome: str
    descricao: str
    def listarQuestoes(self,cursor):
        cursor.execute('SELECT q.* FROM questao q JOIN assunto a USING(id_assunto) WHERE a.id_disciplina=%s',(self.id,))
        return cursor.fetchall()
@dataclass
class Simulado:
    id: int
    nota: float = 0
    data: object = None
    def calcularResultado(self,respostas):
        self.nota=100*sum(r.acertou for r in respostas)/len(respostas)
        return self.nota
    def gerarEstatisticas(self,cursor,tentativa):
        cursor.execute('SELECT d.id_disciplina,d.nome,100*AVG(al.correta) AS nota FROM resposta r JOIN alternativa al USING(id_alternativa) JOIN questao q ON q.id_questao=r.id_questao JOIN assunto a USING(id_assunto) JOIN disciplina d USING(id_disciplina) WHERE r.id_tentativa=%s GROUP BY d.id_disciplina,d.nome',(tentativa,))
        return cursor.fetchall()
@dataclass
class Estudante:
    id: int
    nome: str
    email: str
    def realizarSimulado(self,cursor,objetivo):
        cursor.execute('INSERT INTO simulado(id_usuario,id_objetivo,data_criacao) VALUES(%s,%s,NOW())',(self.id,objetivo))
        return cursor.lastrowid
    def vizualizarPlano(self,cursor):
        cursor.execute('SELECT p.id_plano,i.id_assunto,p.data_fim,a.descricao,d.nome,i.horas_estudo,i.data_prevista,i.status FROM plano_estudo p JOIN plano_item i USING(id_plano) JOIN assunto a USING(id_assunto) JOIN disciplina d USING(id_disciplina) WHERE p.id_usuario=%s ORDER BY p.id_plano DESC,i.data_prevista',(self.id,))
        return cursor.fetchall()
