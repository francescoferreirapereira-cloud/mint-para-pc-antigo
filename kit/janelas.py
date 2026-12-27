#!/usr/bin/python3 -I
"""As janelas abertas, para a página "Fechar programa travado" das Configurações.

  janelas.py            escreve as que a pessoa vê, em JSON: número, título e programa
  janelas.py fechar N   pede para a janela fechar, igual a clicar no X dela
  janelas.py forcar N   encerra o programa dela na marra. O que não foi salvo se perde
"""
import ctypes
import importlib.util
import json
import os
import signal
import sys

guia = importlib.util.spec_from_file_location("ao_passar", os.path.dirname(os.path.abspath(__file__)) + "/ao-passar.py")
base = importlib.util.module_from_spec(guia)
guia.loader.exec_module(base)
X, P, U, I = base.X, base.P, base.U, base.I
X.XSendEvent.argtypes = (P, U, I, ctypes.c_long, P)
X.XKillClient.argtypes = (P, U)


def numeros(tela, janela, nome):
    bruto = base.propriedade(tela, janela, nome, 0)
    return [int.from_bytes(bruto[n:n + 8], sys.byteorder) & 0xffffffff for n in range(0, len(bruto), 8)]


def abertas(tela, raiz):
    fora = {X.XInternAtom(tela, nome, 0) for nome in (b"_NET_WM_WINDOW_TYPE_DOCK", b"_NET_WM_WINDOW_TYPE_DESKTOP", b"_NET_WM_STATE_SKIP_TASKBAR")}
    for janela in reversed(numeros(tela, raiz, b"_NET_CLIENT_LIST")):
        if not fora & {*numeros(tela, janela, b"_NET_WM_WINDOW_TYPE"), *numeros(tela, janela, b"_NET_WM_STATE")}:
            titulo = base.propriedade(tela, janela, b"_NET_WM_NAME", 0).decode("utf-8", "replace")
            programa = base.propriedade(tela, janela, b"WM_CLASS", 0).decode("utf-8", "replace").strip("\0").split("\0")[-1]
            if titulo or programa:
                yield {"janela": janela, "titulo": titulo or programa, "programa": programa}


def principal():
    tela = X.XOpenDisplay(None)
    if not tela:
        sys.exit("Sem tela.")
    X.XSetErrorHandler(base.ignorar)  # uma janela pode fechar bem na hora
    raiz = X.XDefaultRootWindow(tela)
    if len(sys.argv) < 3:
        print(json.dumps(list(abertas(tela, raiz))))
        return
    janela = int(sys.argv[2])
    if janela not in [j["janela"] for j in abertas(tela, raiz)]:
        return  # já fechou
    if sys.argv[1] == "fechar":
        pedido = (ctypes.c_long * 24)(33, 0, 1, 0, janela, X.XInternAtom(tela, b"_NET_CLOSE_WINDOW", 0), 32, 0, 2)
        X.XSendEvent(tela, raiz, 0, 3 << 19, pedido)
    elif sys.argv[1] == "forcar":
        processo = numeros(tela, janela, b"_NET_WM_PID")
        try:
            os.kill(processo[0], signal.SIGKILL)
        except (IndexError, OSError):
            X.XKillClient(tela, janela)
    X.XSync(tela, 0)


if __name__ == "__main__":
    principal()
