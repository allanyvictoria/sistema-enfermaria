from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.dependencies.auth import somente_admin, get_usuario_atual, get_escola_id_atual
from app.models.usuario import Usuario
from app.models.professora import Professora
from app.auth.security import gerar_hash_senha
from app.schemas.usuario import UsuarioCreate, UsuarioUpdate, UsuarioResponse


# somente_admin fica no router inteiro: nenhuma rota abaixo funciona
# para quem não estiver logado como ADMIN.
router = APIRouter(
    prefix="/usuarios",
    tags=["Usuários"],
    dependencies=[Depends(somente_admin)],
)

TIPOS_VALIDOS = {"ADMIN", "ENFERMAGEM", "PROFESSORA"}


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def validar_professora(
    db: Session,
    professora_id: int | None,
    escola_id: int,
    usuario_id: int | None = None,
) -> int:
    if professora_id is None:
        raise HTTPException(
            400,
            "Selecione o cadastro de professora vinculado a este usuário.",
        )

    professora = db.query(Professora.id).filter(
        Professora.id == professora_id,
        Professora.escola_id == escola_id,
        Professora.ativa.is_(True),
    ).first()
    if professora is None:
        raise HTTPException(
            400,
            "A professora selecionada está inativa ou não pertence a esta escola.",
        )

    consulta = db.query(Usuario.id).filter(
        Usuario.professora_id == professora_id,
    )
    if usuario_id is not None:
        consulta = consulta.filter(Usuario.id != usuario_id)
    if consulta.first() is not None:
        raise HTTPException(400, "Este cadastro de professora já está vinculado a outro usuário.")

    return professora_id


@router.get("/", response_model=list[UsuarioResponse])
def listar_usuarios(
    db: Session = Depends(get_db),
    escola_id: int = Depends(get_escola_id_atual),
):
    return (
        db.query(Usuario)
        .filter(Usuario.escola_id == escola_id)
        .order_by(Usuario.nome)
        .all()
    )


@router.post("/", response_model=UsuarioResponse, status_code=201)
def criar_usuario(
    dados: UsuarioCreate,
    db: Session = Depends(get_db),
    escola_id: int = Depends(get_escola_id_atual),
):
    if dados.tipo_acesso not in TIPOS_VALIDOS:
        raise HTTPException(400, "Tipo de acesso inválido")

    professora_id = None
    if dados.tipo_acesso == "PROFESSORA":
        professora_id = validar_professora(
            db, dados.professora_id, escola_id
        )
    elif dados.professora_id is not None:
        raise HTTPException(400, "Somente usuários PROFESSORA podem ser vinculados a uma professora.")

    # Login único por escola (duas escolas podem ter cada uma seu "admin").
    existente = db.query(Usuario).filter(
        Usuario.login == dados.login, Usuario.escola_id == escola_id
    ).first()
    if existente:
        raise HTTPException(400, "Já existe um usuário com esse login nesta escola")

    usuario = Usuario(
        nome=dados.nome,
        login=dados.login,
        escola_id=escola_id,
        senha_hash=gerar_hash_senha(dados.senha),
        tipo_acesso=dados.tipo_acesso,
        professora_id=professora_id,
        ativo=True,
    )

    db.add(usuario)
    db.commit()
    db.refresh(usuario)

    return usuario


@router.put("/{usuario_id}", response_model=UsuarioResponse)
def atualizar_usuario(
    usuario_id: int,
    dados: UsuarioUpdate,
    db: Session = Depends(get_db),
    usuario_logado: Usuario = Depends(get_usuario_atual),
    escola_id: int = Depends(get_escola_id_atual),
):
    usuario = db.query(Usuario).filter(
        Usuario.id == usuario_id, Usuario.escola_id == escola_id
    ).first()
    if not usuario:
        raise HTTPException(404, "Usuário não encontrado")

    if dados.tipo_acesso not in TIPOS_VALIDOS:
        raise HTTPException(400, "Tipo de acesso inválido")

    professora_id = None
    if dados.tipo_acesso == "PROFESSORA":
        professora_id = validar_professora(
            db,
            dados.professora_id if dados.professora_id is not None else usuario.professora_id,
            escola_id,
            usuario.id,
        )
    elif dados.professora_id is not None:
        raise HTTPException(400, "Somente usuários PROFESSORA podem ser vinculados a uma professora.")

    # Trava de segurança: um admin não pode se autodesativar nem
    # tirar o próprio acesso de administrador (evita ficar trancado fora).
    if usuario.id == usuario_logado.id and not dados.ativo:
        raise HTTPException(400, "Você não pode desativar o seu próprio usuário")

    if usuario.id == usuario_logado.id and dados.tipo_acesso != "ADMIN":
        raise HTTPException(400, "Você não pode remover seu próprio acesso de administrador")

    usuario.nome = dados.nome
    usuario.tipo_acesso = dados.tipo_acesso
    usuario.professora_id = professora_id
    usuario.ativo = dados.ativo

    if dados.senha:
        usuario.senha_hash = gerar_hash_senha(dados.senha)

    db.commit()
    db.refresh(usuario)

    return usuario


@router.delete("/{usuario_id}")
def desativar_usuario(
    usuario_id: int,
    db: Session = Depends(get_db),
    usuario_logado: Usuario = Depends(get_usuario_atual),
    escola_id: int = Depends(get_escola_id_atual),
):
    usuario = db.query(Usuario).filter(
        Usuario.id == usuario_id, Usuario.escola_id == escola_id
    ).first()
    if not usuario:
        raise HTTPException(404, "Usuário não encontrado")

    if usuario.id == usuario_logado.id:
        raise HTTPException(400, "Você não pode desativar o seu próprio usuário")

    usuario.ativo = False
    db.commit()

    return {"mensagem": "Usuário desativado com sucesso"}
