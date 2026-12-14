from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session, joinedload

from app.database import SessionLocal
from app.dependencies.auth import admin_ou_enfermagem, qualquer_usuario, get_escola_id_atual
from app.models.aluno import Aluno
from app.models.ocorrencia import Ocorrencia
from app.models.responsavel import Responsavel
from app.schemas.responsavel import (
    ResponsavelCreate,
    ResponsavelResponse,
    ResponsavelDetailResponse,
)


router = APIRouter(
    prefix="/responsaveis",
    tags=["Responsáveis"],
    dependencies=[Depends(admin_ou_enfermagem)],
)


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.get(
    "/",
    response_model=list[ResponsavelDetailResponse],
    dependencies=[Depends(qualquer_usuario)],
)
def listar_responsaveis(
    db: Session = Depends(get_db),
    escola_id: int = Depends(get_escola_id_atual),
):
    # joinedload traz os alunos vinculados junto, evitando N+1 queries
    return (
        db.query(Responsavel)
        .options(joinedload(Responsavel.alunos))
        .filter(Responsavel.escola_id == escola_id)
        .all()
    )


@router.get(
    "/{responsavel_id}",
    response_model=ResponsavelDetailResponse,
    dependencies=[Depends(qualquer_usuario)],
)
def buscar_responsavel(
    responsavel_id: int,
    db: Session = Depends(get_db),
    escola_id: int = Depends(get_escola_id_atual),
):
    responsavel = (
        db.query(Responsavel)
        .options(joinedload(Responsavel.alunos))
        .filter(Responsavel.id == responsavel_id, Responsavel.escola_id == escola_id)
        .first()
    )

    if not responsavel:
        raise HTTPException(status_code=404, detail="Responsável não encontrado")

    return responsavel


@router.post("/", response_model=ResponsavelResponse, status_code=201)
def criar_responsavel(
    dados: ResponsavelCreate,
    db: Session = Depends(get_db),
    escola_id: int = Depends(get_escola_id_atual),
):
    responsavel = Responsavel(**dados.model_dump(), escola_id=escola_id)

    db.add(responsavel)
    db.commit()
    db.refresh(responsavel)

    return responsavel


@router.put("/{responsavel_id}", response_model=ResponsavelResponse)
def atualizar_responsavel(
    responsavel_id: int,
    dados: ResponsavelCreate,
    db: Session = Depends(get_db),
    escola_id: int = Depends(get_escola_id_atual),
):
    responsavel = db.query(Responsavel).filter(
        Responsavel.id == responsavel_id,
        Responsavel.escola_id == escola_id,
    ).first()

    if not responsavel:
        raise HTTPException(status_code=404, detail="Responsável não encontrado")

    for campo, valor in dados.model_dump().items():
        setattr(responsavel, campo, valor)

    db.commit()
    db.refresh(responsavel)
    return responsavel


@router.delete("/{responsavel_id}")
def excluir_responsavel(
    responsavel_id: int,
    db: Session = Depends(get_db),
    escola_id: int = Depends(get_escola_id_atual),
):
    responsavel = db.query(Responsavel).filter(
        Responsavel.id == responsavel_id,
        Responsavel.escola_id == escola_id,
    ).first()

    if not responsavel:
        raise HTTPException(status_code=404, detail="Responsável não encontrado")

    possui_historico = db.query(Ocorrencia.id).filter(
        Ocorrencia.responsavel_buscou_id == responsavel_id
    ).first()
    if possui_historico:
        raise HTTPException(
            status_code=409,
            detail=(
                "Este responsável está registrado em um histórico de atendimento "
                "e não pode ser excluído."
            ),
        )

    responsavel.alunos.clear()
    db.delete(responsavel)
    db.commit()
    return {"mensagem": "Responsável excluído com sucesso"}


# ==========================================
# Vínculo Responsável <-> Aluno (N:N)
# ==========================================
@router.post(
    "/{responsavel_id}/vincular/{aluno_id}",
    response_model=ResponsavelDetailResponse,
    dependencies=[Depends(admin_ou_enfermagem)],
)
def vincular_aluno(
    responsavel_id: int,
    aluno_id: int,
    db: Session = Depends(get_db),
    escola_id: int = Depends(get_escola_id_atual),
):
    responsavel = (
        db.query(Responsavel)
        .options(joinedload(Responsavel.alunos))
        .filter(Responsavel.id == responsavel_id, Responsavel.escola_id == escola_id)
        .first()
    )
    if not responsavel:
        raise HTTPException(status_code=404, detail="Responsável não encontrado")

    aluno = db.query(Aluno).filter(Aluno.id == aluno_id, Aluno.escola_id == escola_id).first()
    if not aluno:
        raise HTTPException(status_code=404, detail="Aluno não encontrado")

    if aluno not in responsavel.alunos:
        responsavel.alunos.append(aluno)
        db.commit()
        db.refresh(responsavel)

    return responsavel


@router.delete(
    "/{responsavel_id}/vincular/{aluno_id}",
    response_model=ResponsavelDetailResponse,
    dependencies=[Depends(admin_ou_enfermagem)],
)
def desvincular_aluno(
    responsavel_id: int,
    aluno_id: int,
    db: Session = Depends(get_db),
    escola_id: int = Depends(get_escola_id_atual),
):
    responsavel = (
        db.query(Responsavel)
        .options(joinedload(Responsavel.alunos))
        .filter(Responsavel.id == responsavel_id, Responsavel.escola_id == escola_id)
        .first()
    )
    if not responsavel:
        raise HTTPException(status_code=404, detail="Responsável não encontrado")

    aluno = db.query(Aluno).filter(Aluno.id == aluno_id, Aluno.escola_id == escola_id).first()
    if not aluno:
        raise HTTPException(status_code=404, detail="Aluno não encontrado")

    if aluno in responsavel.alunos:
        responsavel.alunos.remove(aluno)
        db.commit()
        db.refresh(responsavel)

    return responsavel
