import json
import os
import re
import unittest
import zlib
from datetime import date, datetime, timedelta, timezone

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["SECRET_KEY"] = "test-only-secret-key"

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.auth.security import ALGORITHM, SECRET_KEY
from app.database import Base
from app.main import app
from app.models.aluno import Aluno, aluno_responsavel
from app.models.escola import Escola
from app.models.matricula import Matricula
from app.models.ocorrencia import Ocorrencia
from app.models.professora import Professora
from app.models.profissional_enfermagem import ProfissionalEnfermagem
from app.models.responsavel import Responsavel
from app.models.sala import Sala
from app.models.tipo_ocorrencia import TipoOcorrencia
from app.models.turma import Turma, turma_professora
from app.models.usuario import Usuario
from app.dependencies import auth as auth_dependencies
from app.routes import (
    aluno as aluno_routes,
    dashboard as dashboard_routes,
    matriculas as matriculas_routes,
    ocorrencias as ocorrencias_routes,
    professoras as professoras_routes,
    profissionais as profissionais_routes,
    relatorios as relatorios_routes,
    responsaveis as responsaveis_routes,
    salas as salas_routes,
    tipos_ocorrencia as tipos_ocorrencia_routes,
    turmas as turmas_routes,
    usuarios as usuarios_routes,
)


DB_DEPENDENCIES = [
    auth_dependencies.get_db,
    aluno_routes.get_db,
    dashboard_routes.get_db,
    matriculas_routes.get_db,
    ocorrencias_routes.get_db,
    professoras_routes.get_db,
    profissionais_routes.get_db,
    relatorios_routes.get_db,
    responsaveis_routes.get_db,
    salas_routes.get_db,
    tipos_ocorrencia_routes.get_db,
    turmas_routes.get_db,
    usuarios_routes.get_db,
]


async def asgi_request(path, method="GET", token=None, body=None):
    raw_body = json.dumps(body).encode("utf-8") if body is not None else b""
    headers = [(b"host", b"testserver")]
    if body is not None:
        headers.append((b"content-type", b"application/json"))
    if token:
        headers.append((b"authorization", f"Bearer {token}".encode("ascii")))

    route_path, _, query = path.partition("?")
    scope = {
        "type": "http",
        "asgi": {"version": "3.0", "spec_version": "2.3"},
        "http_version": "1.1",
        "method": method,
        "scheme": "http",
        "path": route_path,
        "raw_path": route_path.encode("ascii"),
        "query_string": query.encode("ascii"),
        "root_path": "",
        "headers": headers,
        "client": ("127.0.0.1", 50000),
        "server": ("testserver", 80),
    }
    request_sent = False
    messages = []

    async def receive():
        nonlocal request_sent
        if not request_sent:
            request_sent = True
            return {
                "type": "http.request",
                "body": raw_body,
                "more_body": False,
            }
        return {"type": "http.disconnect"}

    async def send(message):
        messages.append(message)

    await app(scope, receive, send)
    status_code = next(
        message["status"]
        for message in messages
        if message["type"] == "http.response.start"
    )
    response_body = b"".join(
        message.get("body", b"")
        for message in messages
        if message["type"] == "http.response.body"
    )
    return status_code, response_body


def readable_pdf_content(pdf_bytes):
    streams = re.findall(rb"stream\r?\n(.*?)\r?\nendstream", pdf_bytes, re.DOTALL)
    decoded = []
    for stream in streams:
        try:
            decoded.append(zlib.decompress(stream))
        except zlib.error:
            decoded.append(stream)
    return b"\n".join(decoded)


class AccessControlTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        Base.metadata.create_all(self.engine)
        self.Session = sessionmaker(bind=self.engine, expire_on_commit=False)

        def override_db():
            db = self.Session()
            try:
                yield db
            finally:
                db.close()

        self.override_db = override_db
        for dependency in DB_DEPENDENCIES:
            app.dependency_overrides[dependency] = self.override_db
        self.seed_data()

    def tearDown(self):
        app.dependency_overrides.clear()
        self.engine.dispose()

    def seed_data(self):
        today = date.today()
        now = datetime.now()
        with self.Session() as db:
            db.add_all([
                Escola(id=1, nome="Escola A"),
                Escola(id=2, nome="Escola B"),
            ])
            db.add_all([
                Sala(id=1, escola_id=1, nome="Sala A", ativa=True),
                Sala(id=2, escola_id=1, nome="Sala B", ativa=True),
                Sala(id=3, escola_id=2, nome="Sala C", ativa=True),
            ])
            db.add_all([
                Turma(id=1, nome="Turma A", sala_id=1, turno="MANHA", ano_letivo=today.year, ativa=True),
                Turma(id=2, nome="Turma B", sala_id=2, turno="TARDE", ano_letivo=today.year, ativa=True),
                Turma(id=3, nome="Turma C", sala_id=3, turno="INTEGRAL", ano_letivo=today.year, ativa=True),
            ])
            db.add_all([
                Professora(id=1, escola_id=1, nome="Professora A", ativa=True),
                Professora(id=2, escola_id=1, nome="Professora B", ativa=True),
                Professora(id=3, escola_id=2, nome="Professora C", ativa=True),
                Professora(id=4, escola_id=1, nome="Professora D", ativa=True),
            ])
            db.flush()
            db.execute(turma_professora.insert(), [
                {"id": 1, "turma_id": 1, "professora_id": 1},
                {"id": 2, "turma_id": 2, "professora_id": 2},
                {"id": 3, "turma_id": 3, "professora_id": 3},
            ])
            db.add_all([
                Usuario(
                    id=10, escola_id=1, professora_id=1, nome="Teacher A",
                    login="teacher-a", senha_hash="x", tipo_acesso="PROFESSORA", ativo=True,
                ),
                Usuario(
                    id=11, escola_id=1, professora_id=2, nome="Teacher B",
                    login="teacher-b", senha_hash="x", tipo_acesso="PROFESSORA", ativo=True,
                ),
                Usuario(
                    id=12, escola_id=1, professora_id=None, nome="Unlinked",
                    login="unlinked", senha_hash="x", tipo_acesso="PROFESSORA", ativo=True,
                ),
                Usuario(
                    id=20, escola_id=1, professora_id=None, nome="Admin",
                    login="admin", senha_hash="x", tipo_acesso="ADMIN", ativo=True,
                ),
                Usuario(
                    id=21, escola_id=1, professora_id=None, nome="Nurse",
                    login="nurse", senha_hash="x", tipo_acesso="ENFERMAGEM", ativo=True,
                ),
            ])
            db.add_all([
                Aluno(
                    id=101, escola_id=1, nome="Aluno A", data_nascimento=today,
                    alergias="Amendoim", condicoes_saude="DIAGNOSTICO_PRIVADO",
                    observacoes="NOTA_PRIVADA", cuidados_essenciais="Acionar enfermagem",
                    ativo=True, criado_em=now,
                ),
                Aluno(
                    id=102, escola_id=1, nome="Aluno B", data_nascimento=today,
                    alergias=None, condicoes_saude="Condição B", observacoes=None,
                    cuidados_essenciais=None, ativo=True, criado_em=now,
                ),
                Aluno(
                    id=103, escola_id=2, nome="Aluno C", data_nascimento=today,
                    alergias=None, condicoes_saude=None, observacoes=None,
                    cuidados_essenciais=None, ativo=True, criado_em=now,
                ),
            ])
            db.add_all([
                Matricula(id=1, aluno_id=101, turma_id=1, data_inicio=today),
                Matricula(id=2, aluno_id=102, turma_id=2, data_inicio=today),
                Matricula(id=3, aluno_id=103, turma_id=3, data_inicio=today),
            ])
            db.add_all([
                Responsavel(
                    id=1, escola_id=1, nome="Responsavel A", parentesco="Mãe",
                    telefone_principal="555-0101", autorizado_buscar=True,
                ),
                TipoOcorrencia(id=1, escola_id=1, nome="TIPO_CLINICO_PRIVADO", ativo=True),
                TipoOcorrencia(id=2, escola_id=1, nome="Tipo B", ativo=True),
                ProfissionalEnfermagem(
                    id=1, escola_id=1, nome="Enfermeiro", funcao="ENFERMEIRO", ativa=True,
                ),
            ])
            db.flush()
            db.execute(aluno_responsavel.insert().values(aluno_id=101, responsavel_id=1))
            db.add_all([
                Ocorrencia(
                    id=1, aluno_id=101, data_hora=now, criado_em=now,
                    professora_id=1, profissional_id=1, usuario_registrou_id=21,
                    tipo_ocorrencia_id=1, descricao="HISTORICO_CLINICO_PRIVADO",
                    conduta="MEDICAMENTO_PRIVADO", resultado="RETORNOU_SALA",
                    observacoes="ANOTACAO_PRIVADA",
                ),
                Ocorrencia(
                    id=2, aluno_id=102, data_hora=now, criado_em=now,
                    professora_id=2, profissional_id=1, usuario_registrou_id=21,
                    tipo_ocorrencia_id=2, descricao="HISTORICO_OUTRA_TURMA",
                    conduta="Conduta B", resultado="RETORNOU_SALA",
                ),
            ])
            db.commit()

    def token_for(self, usuario_id):
        with self.Session() as db:
            usuario = db.get(Usuario, usuario_id)
            claims = {
                "sub": str(usuario.id),
                "escola_id": usuario.escola_id,
                "exp": datetime.now(timezone.utc) + timedelta(minutes=10),
            }
        from jose import jwt

        return jwt.encode(claims, SECRET_KEY, algorithm=ALGORITHM)

    async def request_as(self, usuario_id, path, method="GET", body=None):
        return await asgi_request(path, method, self.token_for(usuario_id), body)

    async def test_teacher_reads_assigned_students_and_only_safety_fields(self):
        status_code, body = await self.request_as(10, "/alunos/")
        self.assertEqual(status_code, 200)
        students = json.loads(body)
        self.assertEqual([student["id"] for student in students], [101])
        student = students[0]
        self.assertEqual(student["alergias"], "Amendoim")
        self.assertEqual(student["cuidados_essenciais"], "Acionar enfermagem")
        self.assertIsNone(student["condicoes_saude"])
        self.assertIsNone(student["observacoes"])
        self.assertEqual(student["responsaveis"], [])
        self.assertNotIn(b"DIAGNOSTICO_PRIVADO", body)
        self.assertNotIn(b"NOTA_PRIVADA", body)

        status_code, body = await self.request_as(10, "/alunos/101")
        self.assertEqual(status_code, 200)
        self.assertNotIn(b"Responsavel A", body)

        status_code, _ = await self.request_as(10, "/alunos/102")
        self.assertEqual(status_code, 404)
        status_code, _ = await self.request_as(10, "/alunos/103")
        self.assertEqual(status_code, 404)

    async def test_teacher_cannot_read_clinical_history_or_contacts(self):
        for path in [
            "/alunos/101/historico",
            "/ocorrencias/",
            "/responsaveis/",
            "/professoras/",
            "/salas/",
            "/relatorios/diario",
            "/relatorios/aluno/101",
        ]:
            with self.subTest(path=path):
                status_code, _ = await self.request_as(10, path)
                self.assertEqual(status_code, 403)

    async def test_teacher_cannot_write_and_staff_can_write(self):
        student_update = {
            "nome": "Aluno A",
            "data_nascimento": date.today().isoformat(),
            "alergias": "Amendoim",
            "condicoes_saude": "Atualizado",
            "cuidados_essenciais": "Acionar enfermagem",
            "observacoes": None,
        }
        status_code, _ = await self.request_as(
            10, "/alunos/101", "PUT", student_update
        )
        self.assertEqual(status_code, 403)

        status_code, _ = await self.request_as(
            10,
            "/matriculas/",
            "POST",
            {
                "aluno_id": 101,
                "turma_id": 1,
                "data_inicio": date.today().isoformat(),
            },
        )
        self.assertEqual(status_code, 403)

        status_code, _ = await self.request_as(10, "/usuarios/", "GET")
        self.assertEqual(status_code, 403)

        status_code, _ = await self.request_as(
            21, "/alunos/101", "PUT", student_update
        )
        self.assertEqual(status_code, 200)

        status_code, _ = await self.request_as(21, "/ocorrencias/")
        self.assertEqual(status_code, 200)

        status_code, _ = await self.request_as(21, "/responsaveis/")
        self.assertEqual(status_code, 200)

        status_code, body = await self.request_as(21, "/alunos/101")
        self.assertEqual(status_code, 200)
        self.assertIn(b"Atualizado", body)

        status_code, _ = await self.request_as(20, "/relatorios/diario")
        self.assertEqual(status_code, 200)

        status_code, _ = await self.request_as(20, "/relatorios/aluno/101")
        self.assertEqual(status_code, 200)

    async def test_staff_can_update_responsavel_within_school_only(self):
        status_code, body = await self.request_as(
            21,
            "/responsaveis/1",
            "PUT",
            {
                "nome": "Responsavel Atualizado",
                "parentesco": "Avó",
                "telefone_principal": "555-0199",
                "telefone_secundario": None,
                "email": "atualizado@example.test",
                "autorizado_buscar": False,
            },
        )
        self.assertEqual(status_code, 200)
        self.assertEqual(json.loads(body)["nome"], "Responsavel Atualizado")

        with self.Session() as db:
            db.add(Responsavel(
                id=2, escola_id=2, nome="Responsavel Escola B", parentesco="Pai",
                telefone_principal="555-0202", autorizado_buscar=True,
            ))
            db.commit()

        status_code, _ = await self.request_as(
            21,
            "/responsaveis/2",
            "PUT",
            {
                "nome": "Alteração Indevida",
                "parentesco": "Pai",
                "telefone_principal": "555-0000",
                "autorizado_buscar": True,
            },
        )
        self.assertEqual(status_code, 404)

    async def test_responsavel_delete_preserves_occurrence_history(self):
        with self.Session() as db:
            occurrence = db.get(Ocorrencia, 1)
            occurrence.responsavel_buscou_id = 1
            db.add(Responsavel(
                id=2, escola_id=1, nome="Responsavel sem histórico", parentesco="Pai",
                telefone_principal="555-0102", autorizado_buscar=True,
            ))
            db.commit()
            aluno = db.get(Aluno, 101)
            responsavel_sem_historico = db.get(Responsavel, 2)
            aluno.responsaveis.append(responsavel_sem_historico)
            db.commit()

        status_code, _ = await self.request_as(21, "/responsaveis/1", "DELETE")
        self.assertEqual(status_code, 409)

        status_code, body = await self.request_as(21, "/responsaveis/2", "DELETE")
        self.assertEqual(status_code, 200)
        self.assertIn(b"exclu", body.lower())

        with self.Session() as db:
            self.assertIsNotNone(db.get(Responsavel, 1))
            self.assertIsNone(db.get(Responsavel, 2))
            self.assertEqual(
                db.query(aluno_responsavel)
                .filter_by(aluno_id=101, responsavel_id=2)
                .count(),
                0,
            )

        status_code, _ = await self.request_as(10, "/responsaveis/1", "DELETE")
        self.assertEqual(status_code, 403)

    async def test_teacher_gets_only_aggregated_assigned_class_reports(self):
        status_code, body = await self.request_as(10, "/dashboard/resumo")
        self.assertEqual(status_code, 200)
        dashboard = json.loads(body)
        self.assertEqual(dashboard["indicadores"]["atendimentos_mes"], 1)
        self.assertEqual(dashboard["graficos"]["por_tipo"], [])
        self.assertEqual(
            [item["turma"] for item in dashboard["graficos"]["por_sala"]],
            ["Turma A"],
        )

        start = (date.today() - timedelta(days=6)).isoformat()
        for path in [
            f"/relatorios/semanal?data_inicio={start}",
            f"/relatorios/mensal?mes={date.today().month}&ano={date.today().year}",
        ]:
            with self.subTest(path=path):
                status_code, pdf = await self.request_as(10, path)
                self.assertEqual(status_code, 200)
                content = readable_pdf_content(pdf)
                self.assertNotIn(b"Aluno A", content)
                self.assertNotIn(b"HISTORICO_CLINICO_PRIVADO", content)
                self.assertNotIn(b"MEDICAMENTO_PRIVADO", content)
                self.assertNotIn(b"TIPO_CLINICO_PRIVADO", content)

    async def test_unlinked_teacher_and_unauthenticated_user_are_denied(self):
        status_code, _ = await self.request_as(12, "/alunos/")
        self.assertEqual(status_code, 403)

        status_code, _ = await asgi_request("/alunos/")
        self.assertEqual(status_code, 401)

    async def test_professor_account_link_is_unique_and_school_scoped(self):
        from fastapi import HTTPException

        with self.Session() as db:
            self.assertEqual(
                usuarios_routes.validar_professora(db, 4, 1),
                4,
            )
            with self.assertRaises(HTTPException):
                usuarios_routes.validar_professora(db, 1, 1)
            with self.assertRaises(HTTPException):
                usuarios_routes.validar_professora(db, 3, 1)


if __name__ == "__main__":
    unittest.main()
