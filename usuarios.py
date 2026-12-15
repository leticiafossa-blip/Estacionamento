"""Usuários do site e senhas (guardadas cifradas, nunca em texto aberto).

Perfis:
  aluno  -> Vagas agora
  guarda -> Painel do guarda
  admin  -> tudo: as duas telas + Detecção dos carros e Configurar câmeras

Trocar ou criar uma senha (no terminal, na pasta do projeto):
  python usuarios.py <usuario> <perfil> <senha>
  ex.: python usuarios.py guarda guarda MinhaSenhaNova

As senhas ficam em usuarios.json como PBKDF2-SHA256 com sal: dá para
enviar esse arquivo ao GitHub sem expor as senhas.
"""

import hashlib
import hmac
import json
import os
import secrets
import sys

RAIZ = os.path.dirname(os.path.abspath(__file__))
ARQUIVO = os.path.join(RAIZ, 'usuarios.json')  # fora de config/: lá cada .json é uma câmera
PERFIS = ('aluno', 'guarda', 'admin')
NOME_PERFIL = {'aluno': 'Aluno', 'guarda': 'Guarda', 'admin': 'Administração'}
_ITERACOES = 200_000


def _cifrar(senha, sal):
    return hashlib.pbkdf2_hmac('sha256', senha.encode('utf-8'), bytes.fromhex(sal), _ITERACOES).hex()


def carregar():
    if not os.path.exists(ARQUIVO):
        return {}
    with open(ARQUIVO, encoding='utf-8') as arquivo:
        return json.load(arquivo)


def definir(usuario, perfil, senha):
    if perfil not in PERFIS:
        raise ValueError(f'perfil deve ser um de {PERFIS}')
    usuarios = carregar()
    sal = secrets.token_hex(16)
    usuarios[usuario.strip().lower()] = dict(perfil=perfil, sal=sal, senha=_cifrar(senha, sal))
    with open(ARQUIVO, 'w', encoding='utf-8') as arquivo:
        json.dump(usuarios, arquivo, ensure_ascii=False, indent=2)


def entrar(usuario, senha):
    """Perfil do usuário se a senha confere, senão None."""
    dados = carregar().get((usuario or '').strip().lower())
    if not dados or not senha:
        return None
    if hmac.compare_digest(_cifrar(senha, dados['sal']), dados['senha']):
        return dados['perfil']
    return None


if __name__ == '__main__':
    if len(sys.argv) != 4:
        print(__doc__)
        sys.exit(1)
    definir(*sys.argv[1:])
    print(f'Usuário "{sys.argv[1]}" salvo com o perfil {sys.argv[2]}.')
