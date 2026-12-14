from collections.abc import Callable

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jose import JWTError, jwt
from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.auth.security import ALGORITHM, SECRET_KEY
from app.database import SessionLocal
from app.models.aluno import Aluno
from app.models.matricula import Matricula
from app.models.professora import Professora
from app.models.sala import Sala
from app.models.turma import Turma
from app.models.usuario import Usuario

security = HTTPBearer(auto_error=False)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_usuario_atual(
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
    db: Session = Depends(get_db),
) -> Usuario:
    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token ausente ou inválido.",
        )

    token = credentials.credentials

    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido ou expirado.",
        )

    usuario_id = payload.get("sub")
    if usuario_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token sem usuário válido.",
        )

    escola_id_token = payload.get("escola_id")
    if escola_id_token is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token sem escola válida. Faça login novamente.",
        )

    usuario = db.get(Usuario, int(usuario_id))
    if usuario is None or not usuario.ativo:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuário inválido ou inativo.",
        )

    # Checagem cruzada: se a escola do usuário no banco mudou desde que o
    # token foi emitido (ex: usuário foi movido de escola), o token velho
    # não pode continuar valendo pra escola antiga.
    if usuario.escola_id != int(escola_id_token):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido para esta escola. Faça login novamente.",
        )

    return usuario


def get_escola_id_atual(
    usuario: Usuario = Depends(get_usuario_atual),
) -> int:
    """
    Dependency pronta pra Etapa 4: qualquer rota que precise filtrar
    dados por escola pode usar `escola_id: int = Depends(get_escola_id_atual)`
    em vez de extrair isso na mão em cada endpoint.
    """
    return usuario.escola_id


def get_professora_id_atual(
    usuario: Usuario = Depends(get_usuario_atual),
    db: Session = Depends(get_db),
) -> int | None:
    if usuario.tipo_acesso != "PROFESSORA":
        return None

    if usuario.professora_id is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Usuário professora ainda não está vinculado a um cadastro de professora.",
        )

    professora = db.query(Professora.id).filter(
        Professora.id == usuario.professora_id,
        Professora.escola_id == usuario.escola_id,
        Professora.ativa.is_(True),
    ).first()
    if professora is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="O cadastro de professora vinculado está inativo ou não pertence à escola do usuário.",
        )

    return usuario.professora_id


def alunos_atribuidos_a_professora(professora_id: int, escola_id: int):
    return and_(
        Aluno.escola_id == escola_id,
        Aluno.ativo.is_(True),
        Aluno.matriculas.any(
            and_(
                Matricula.data_fim.is_(None),
                Matricula.turma.has(
                    and_(
                        Turma.ativa.is_(True),
                        Turma.sala_id.in_(
                            select(Sala.id).where(
                                Sala.escola_id == escola_id,
                                Sala.ativa.is_(True),
                            )
                        ),
                        Turma.professoras.any(
                            and_(
                                Professora.id == professora_id,
                                Professora.escola_id == escola_id,
                                Professora.ativa.is_(True),
                            )
                        ),
                    )
                ),
            )
        ),
    )


def requer_perfil(*perfis: str) -> Callable[[Usuario], Usuario]:
    def dependencia(usuario: Usuario = Depends(get_usuario_atual)) -> Usuario:
        if usuario.tipo_acesso not in perfis:
            perfis_texto = ", ".join(perfis)
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Acesso negado. Permissão necessária: {perfis_texto}.",
            )
        return usuario

    return dependencia


somente_admin = requer_perfil("ADMIN")
somente_enfermagem = requer_perfil("ENFERMAGEM")
admin_ou_enfermagem = requer_perfil("ADMIN", "ENFERMAGEM")
qualquer_usuario = requer_perfil("ADMIN", "ENFERMAGEM", "PROFESSORA")
