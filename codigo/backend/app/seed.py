"""Dados de demonstração — claramente marcados como DEMO.

Uso: ./venv/Scripts/python.exe -m app.seed
"""

from __future__ import annotations

from app.core.database import Base, SessionLocal, engine
from app.core.security import hash_senha
from app.models.enums import PapelUsuario
from app.models.models import Empresa, Produto, Usuario

PRODUTOS_DEMO = [
    # nome, categoria, preco, estoque, peso da unidade em gramas (necessario pra simular sensor de peso)
    ("Batata frita 100g", "Snacks", 8.50, 40, 100),
    ("Refrigerante lata 350ml", "Bebidas", 5.00, 60, 350),
    ("Água mineral 500ml", "Bebidas", 3.00, 80, 500),
    ("Chocolate ao leite 90g", "Doces", 7.00, 35, 90),
    ("Salgadinho de milho 90g", "Snacks", 6.50, 30, 90),
    ("Biscoito recheado 130g", "Doces", 4.50, 50, 130),
    ("Energético lata 250ml", "Bebidas", 9.00, 25, 250),
    ("Chiclete", "Doces", 2.00, 100, 15),
]


def seed() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if db.query(Usuario).count() > 0:
            print("Seed já aplicado antes — nada a fazer.")
            return

        empresa = Empresa(nome="Loja Demo")
        db.add(empresa)
        db.flush()

        usuarios = {
            "admin": Usuario(empresa_id=empresa.id, nome="Admin DEMO", email="admin@demo.smartstockvision.com",
                              senha_hash=hash_senha("demo1234"), papel=PapelUsuario.ADMIN),
            "proprietario": Usuario(empresa_id=empresa.id, nome="Proprietário DEMO", email="proprietario@demo.smartstockvision.com",
                                     senha_hash=hash_senha("demo1234"), papel=PapelUsuario.PROPRIETARIO),
            "operador": Usuario(empresa_id=empresa.id, nome="Operador DEMO", email="operador@demo.smartstockvision.com",
                                 senha_hash=hash_senha("demo1234"), papel=PapelUsuario.OPERADOR),
        }
        for u in usuarios.values():
            db.add(u)

        for nome, categoria, preco, estoque, peso_unitario_g in PRODUTOS_DEMO:
            db.add(Produto(empresa_id=empresa.id, nome=nome, categoria=categoria, preco=preco, quantidade_estoque=estoque,
                            estoque_minimo=10, peso_unitario_g=peso_unitario_g))

        db.commit()
        print("Seed DEMO criado: 3 usuários, 8 produtos.")
        print("Login de teste: proprietario@demo.smartstockvision.com / demo1234")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
