#!/usr/bin/python3 -I
"""Entre o vídeo ligar e a tela de senha aparecer a tela ficaria preta: deixa a imagem da abertura no fundo.

O LightDM chama o pintar.sh antes da tela de senha e espera ele. Lê a imagem já sem compressão: só copia para a tela.
"""
import ctypes
import os

AQUI = os.path.dirname(os.path.abspath(__file__))
P, U, I, N = ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_uint
X = ctypes.CDLL("libX11.so.6")
for nome, volta, *entradas in (
        ("XOpenDisplay", P, P), ("XDefaultRootWindow", U, P), ("XDisplayWidth", I, P, I), ("XDisplayHeight", I, P, I),
        ("XDefaultDepth", I, P, I), ("XDefaultVisual", P, P, I), ("XDefaultGC", P, P, I), ("XSync", I, P, I),
        ("XCreatePixmap", U, P, U, N, N, N), ("XCreateImage", P, P, P, N, I, I, P, N, N, I, I), ("XClearWindow", I, P, U),
        ("XPutImage", I, P, U, P, P, I, I, I, I, N, N), ("XSetWindowBackgroundPixmap", I, P, U, U), ("XCloseDisplay", I, P),
        ("XCreateBitmapFromData", U, P, U, P, N, N), ("XCreatePixmapCursor", U, P, U, U, P, P, N, N), ("XDefineCursor", I, P, U, U)):
    funcao = getattr(X, nome)
    funcao.restype, funcao.argtypes = volta, entradas

tela = X.XOpenDisplay(None)
if tela:
    raiz = X.XDefaultRootWindow(tela)
    # sem ponteiro até a tela de senha abrir: com ele parece que já dá para digitar, e a tecla se perderia
    nada, cor = X.XCreateBitmapFromData(tela, raiz, bytes(8), 8, 8), bytes(16)
    X.XDefineCursor(tela, raiz, X.XCreatePixmapCursor(tela, nada, nada, cor, cor, 0, 0))
    X.XSync(tela, 0)
    larg, alt = X.XDisplayWidth(tela, 0), X.XDisplayHeight(tela, 0)
    with open(AQUI + "/abertura-%dx%d.cru" % (larg, alt), "rb") as arq:  # outra tela ligada: deixa preto mesmo
        dados = arq.read()
    fundo = X.XDefaultDepth(tela, 0)
    if fundo == 24 and len(dados) == larg * alt * 4:
        tinta = X.XDefaultGC(tela, 0)
        imagem = X.XCreateImage(tela, X.XDefaultVisual(tela, 0), fundo, 2, 0, dados, larg, alt, 32, 0)
        quadro = X.XCreatePixmap(tela, raiz, larg, alt, fundo)
        X.XPutImage(tela, quadro, tinta, imagem, 0, 0, 0, 0, larg, alt)
        X.XSetWindowBackgroundPixmap(tela, raiz, quadro)
        X.XClearWindow(tela, raiz)
        X.XSync(tela, 0)
    X.XCloseDisplay(tela)
