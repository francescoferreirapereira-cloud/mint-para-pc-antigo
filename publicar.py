#!/usr/bin/env python3
"""Fecha uma versão nova do kit: confere, empacota e assina. Depois é só enviar ao GitHub (git push).

  python3 publicar.py --chave CAMINHO_DA_CHAVE --novidade "Botão X mudou de lugar" [--novidade "..."]
  python3 publicar.py --conferir     só confere o que já está em publicado/

A chave nunca entra neste repositório. O notebook só aceita o que ela assinou.
"""
import argparse
import ast
import datetime
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import zipfile

AQUI = os.path.dirname(os.path.abspath(__file__))
KIT, PUBLICADO = AQUI + "/kit", AQUI + "/publicado"
PRECISA = ("montar-visual.sh", "migrar.sh", "central-rapida.py", "configuracoes.py", "posicao.py", "seguranca.py", "atualizar.py", "chave", "icones/menu.svg", "icones/central-nova.svg",
           "atualizador/kit-sistema", "atualizador/instalar-atualizador.sh", "desempenho/instalar-desempenho.sh", "desempenho/62-kit-pendrive.rules", "ligeiro.py", "janelas.py", "procurar.py",
           "desempenho/ligar/instalar-ligar.sh", "desempenho/ligar/entrar-sem-esperar-rede.service", "desempenho/ligar/kit-ligar-guarda", "desempenho/ligar/kit-adiantar", "desempenho/ligar/vez",
           "desempenho/medir/instalar-medir.sh", "desempenho/medir/kit-medir-ligada", "desempenho/fundo/instalar-fundo.sh", "desempenho/fundo/kitfundo.slice",
           "tela-de-bloqueio/instalar-bloqueio.sh", "tela-de-bloqueio/tela.py", "tela-de-bloqueio/kit-tela", "tema.py", "seguranca/instalar-seguranca.sh", "seguranca/policies.json",
           "ao-passar.py", "abrir-site.py", "tirar-print.py", "escritorio.py", "programa-do-windows.py", "abertura.py", "abertura/instalar-abertura.sh", "abertura/ponto.png", "abertura/pintar.sh")


def arquivos():
    for raiz, pastas, nomes in os.walk(KIT):
        pastas[:] = sorted(p for p in pastas if p != "__pycache__")
        for nome in sorted(nomes):
            caminho = os.path.join(raiz, nome)
            yield caminho, os.path.relpath(caminho, KIT)


def conferir_fonte():
    nomes = {nome for _, nome in arquivos()}
    faltam = [nome for nome in PRECISA if nome not in nomes]
    if faltam:
        sys.exit("Faltam arquivos no kit: " + ", ".join(faltam))
    for caminho, nome in arquivos():
        if os.path.islink(caminho):
            sys.exit("O kit não pode ter atalho: " + nome)
        with open(caminho, "rb") as arq:
            dados = arq.read()
        if b"PRIVATE KEY" in dados:
            sys.exit("Tem uma chave secreta em %s. Tire antes de publicar." % nome)
        if nome.endswith(".py") or nome in ("atualizador/kit-sistema", "desempenho/ligar/kit-adiantar"):
            ast.parse(dados)
        elif nome.endswith(".sh"):
            subprocess.run(["bash", "-n", caminho], check=True)
        elif nome.endswith(".json"):
            json.loads(dados)


def empacotar():
    """Mesmos arquivos, mesmo pacote: sem data nem dono dentro."""
    saida = io.BytesIO()
    with zipfile.ZipFile(saida, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as pacote:
        for caminho, nome in arquivos():
            parte = zipfile.ZipInfo(nome, (2026, 1, 1, 0, 0, 0))
            executa = nome.endswith(".sh") or nome in ("atualizador/kit-sistema", "desempenho/modo-cpu", "abertura/pintar.sh", "central-rapida.py", "posicao.py", "atualizar.py")
            parte.external_attr = (0o100755 if executa else 0o100644) << 16
            parte.compress_type = zipfile.ZIP_DEFLATED
            with open(caminho, "rb") as arq:
                pacote.writestr(parte, arq.read())
    return saida.getvalue()


def assinatura_vale():
    with open(PUBLICADO + "/versao.json", "rb") as arq:
        bruto = arq.read()
    certo = subprocess.run(["ssh-keygen", "-Y", "verify", "-f", KIT + "/chave", "-I", "kit-notebook", "-n", "kit-notebook",
                            "-s", PUBLICADO + "/versao.json.sig"], input=bruto, capture_output=True).returncode == 0
    versao = json.loads(bruto)
    with open("%s/%s" % (PUBLICADO, versao["arquivo"]), "rb") as arq:
        return certo and hashlib.sha256(arq.read()).hexdigest() == versao["sha256"], versao


def principal():
    args = argparse.ArgumentParser(description="Fecha uma versão nova do kit")
    args.add_argument("--chave")
    args.add_argument("--novidade", action="append", default=[])
    args.add_argument("--conferir", action="store_true")
    pedido = args.parse_args()
    if pedido.conferir:
        certo, versao = assinatura_vale()
        print("Versão %d: %s" % (versao["numero"], "assinatura e pacote certos" if certo else "NÃO CONFERE"))
        return 0 if certo else 1
    if not shutil.which("ssh-keygen"):
        sys.exit("Falta o ssh-keygen: instale o openssh-client.")
    if not pedido.chave or not pedido.novidade:
        args.error("preciso da --chave e de pelo menos uma --novidade")
    if len(pedido.novidade) > 6:
        args.error("a tela só mostra 6 novidades: junte ou tire alguma")
    antes = 0
    if os.path.exists(PUBLICADO + "/versao.json"):
        with open(PUBLICADO + "/versao.json", encoding="utf-8") as arq:
            antes = json.load(arq)["numero"]
    versao = {"numero": antes + 1, "data": datetime.date.today().strftime("%d/%m/%Y"), "novidades": pedido.novidade}
    with open(KIT + "/versao.json", "w", encoding="utf-8") as arq:
        json.dump(versao, arq, ensure_ascii=False, indent=1)
    conferir_fonte()
    pacote = empacotar()
    os.makedirs(PUBLICADO, exist_ok=True)
    versao.update(arquivo="kit-%d.zip" % versao["numero"], sha256=hashlib.sha256(pacote).hexdigest())
    with open("%s/%s" % (PUBLICADO, versao["arquivo"]), "wb") as arq:
        arq.write(pacote)
    bruto = json.dumps(versao, ensure_ascii=False, indent=1).encode()
    feito = subprocess.run(["ssh-keygen", "-Y", "sign", "-f", pedido.chave, "-n", "kit-notebook"], input=bruto, capture_output=True)
    if feito.returncode:
        sys.exit("Não consegui assinar: " + feito.stderr.decode())
    for nome, dados in (("versao.json", bruto), ("versao.json.sig", feito.stdout)):
        with open(PUBLICADO + "/" + nome, "wb") as arq:
            arq.write(dados)
    certo, _ = assinatura_vale()
    if not certo:
        sys.exit("A assinatura não bate com a chave do kit. Não envie.")
    print("Versão %d pronta (%d KB). Falta enviar: git add -A && git commit && git push" % (versao["numero"], len(pacote) // 1024))
    return 0


if __name__ == "__main__":
    sys.exit(principal())
