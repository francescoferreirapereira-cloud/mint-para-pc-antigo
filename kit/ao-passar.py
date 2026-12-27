#!/usr/bin/python3 -I
"""Duas coisas que o Xfce não faz sozinho. Fica dormindo até o X avisar, e só usa a libX11 e a libXi, para gastar pouca memória.

1. Abre a central rápida quando o mouse para em cima do botão dela, na ponta direita da barra. O X avisa quando o mouse
   entra na barra, e só enquanto ele está ali este programa olha onde ele parou. Quem fecha depois é a própria central
   (ficar_de_olho). Com um programa em tela cheia a barra fica embaixo dele, o mouse não entra nela e nada abre.
2. A tecla Windows sozinha abre o menu. Se ela ficasse nos atalhos do Xfce, o Xfce segurava o teclado enquanto ela está
   apertada e Windows + seta nunca chegava em quem encaixa as janelas. Aqui ninguém segura o teclado: o X avisa cada tecla,
   este programa só olha se é a Windows (não guarda nada), e o menu abre quando ela é solta sem outra tecla ou clique no meio.
   Pegar a tecla e devolver (XAllowEvents) não serve: num computador lento, a seta ficava presa repetindo sozinha.
"""
import contextlib
import ctypes
import fcntl
import json
import os
import select
import signal
import subprocess
import sys
import time

PARADO = 0.35  # segundos em cima do botão: passar rápido não abre
PONTA = 46  # largura do botão, contando da beirada da tela
ENTRAR, SAIR, MUDOU = 7, 8, 28  # EnterNotify, LeaveNotify, PropertyNotify
GERAL = 35  # GenericEvent
APERTOU, SOLTOU, CLICOU = 13, 14, 15  # avisos crus do XInput 2: chegam mesmo com outro programa segurando o teclado
WINDOWS = (0xffeb, 0xffec)  # Super_L, Super_R

P, U, I = ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int
X = ctypes.CDLL("libX11.so.6")
for nome, volta, *entradas in (
        ("XOpenDisplay", P, P), ("XDefaultRootWindow", U, P), ("XDisplayWidth", I, P, I), ("XDisplayHeight", I, P, I),
        ("XInternAtom", U, P, ctypes.c_char_p, I), ("XSelectInput", I, P, U, ctypes.c_long), ("XSync", I, P, I),
        ("XPending", I, P), ("XNextEvent", I, P, P), ("XFree", I, P), ("XConnectionNumber", I, P),
        ("XQueryPointer", I, P, U, *[P] * 7), ("XGetWindowProperty", I, P, U, U, *[ctypes.c_long] * 2, I, U, *[P] * 5),
        ("XKeysymToKeycode", ctypes.c_ubyte, P, U), ("XGrabKey", I, P, I, ctypes.c_uint, U, I, I, I), ("XUngrabKey", I, P, I, ctypes.c_uint, U),
        ("XQueryExtension", I, P, ctypes.c_char_p, P, P, P), ("XGetEventData", I, P, P), ("XFreeEventData", None, P, P)):
    funcao = getattr(X, nome)
    funcao.restype, funcao.argtypes = volta, entradas
TRATA = ctypes.CFUNCTYPE(I, P, P)
negadas = []


@TRATA
def ignorar(_, erro):
    """A barra pode ter fechado bem na hora. Tecla negada (BadAccess no XGrabKey) é porque tem dono."""
    if ctypes.string_at(erro + 4 * ctypes.sizeof(P), 2) == b"\x0a\x21":
        negadas.append(True)
    return 0


class Mascara(ctypes.Structure):  # XIEventMask
    _fields_ = [("aparelho", I), ("tamanho", I), ("bits", ctypes.c_char_p)]


def mandar(*comando):
    """Sem esperar."""
    with contextlib.suppress(OSError):
        subprocess.Popen(comando, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def mouse(tela, raiz):
    """Onde ele está, e o que está apertado: botões dele, Shift, Ctrl e Alt."""
    x, y, apertados, sobra = I(), I(), ctypes.c_uint(), U()
    X.XQueryPointer(tela, raiz, *map(ctypes.byref, (sobra, sobra, x, y, sobra, sobra, apertados)))
    return x.value, y.value, apertados.value


class TeclaWindows:
    """Windows sozinha abre o menu. Com outra tecla, não faz nada: a combinação é de quem cuida das janelas."""

    def __init__(self, tela, raiz):
        self.tela, self.raiz, self.sozinha, self.teclas, self.numero = tela, raiz, False, set(), I()
        try:
            self.xi = ctypes.CDLL("libXi.so.6")
        except OSError:
            return
        self.xi.XIQueryVersion.argtypes, self.xi.XISelectEvents.argtypes = (P, P, P), (P, U, P, I)
        maior, menor, outro = I(2), I(2), I()
        if not X.XQueryExtension(tela, b"XInputExtension", ctypes.byref(self.numero), ctypes.byref(outro), ctypes.byref(outro)) or \
                self.xi.XIQueryVersion(tela, ctypes.byref(maior), ctypes.byref(menor)):
            return
        self.teclas = {X.XKeysymToKeycode(tela, simbolo) for simbolo in WINDOWS} - {0}
        self.escutar(APERTOU, SOLTOU)

    def escutar(self, *avisos):
        bits = bytearray(3)
        for aviso in avisos:
            bits[aviso >> 3] |= 1 << (aviso & 7)
        self.xi.XISelectEvents(self.tela, self.raiz, ctypes.byref(Mascara(1, 3, bytes(bits))), 1)
        X.XSync(self.tela, 0)

    def livre(self, tecla):
        """Nos atalhos do Xfce, é ele que abre o menu: aqui abriria e fecharia."""
        negadas.clear()
        X.XGrabKey(self.tela, tecla, 0, self.raiz, 0, 1, 1)
        X.XUngrabKey(self.tela, tecla, 0, self.raiz)
        X.XSync(self.tela, 0)
        return not negadas

    def aviso(self, evento):
        inteiros = ctypes.cast(evento, ctypes.POINTER(I))
        if inteiros[8] != self.numero.value or not X.XGetEventData(self.tela, evento):
            return
        qual, tecla = inteiros[9], ctypes.cast(evento[6], ctypes.POINTER(I))[14]
        X.XFreeEventData(self.tela, evento)
        if qual != CLICOU and tecla in self.teclas:
            if qual == APERTOU:
                self.escutar(APERTOU, SOLTOU, CLICOU)
                self.sozinha = not mouse(self.tela, self.raiz)[2] & 0x1f8d  # Shift, Ctrl, Alt, AltGr ou um botão do mouse já apertado
                return
            self.escutar(APERTOU, SOLTOU)
            if self.sozinha and self.livre(tecla):
                mandar("xfce4-popup-whiskermenu")
        if qual != SOLTOU or tecla in self.teclas:
            self.sozinha = False


def propriedade(tela, janela, nome, tipo):
    """Bytes de uma propriedade. Listas de janelas vêm em pedaços de 8 bytes."""
    achou, formato, quantos, resto, dados = U(), I(), U(), U(), P()
    if X.XGetWindowProperty(tela, janela, X.XInternAtom(tela, nome, 0), 0, 4096, 0, tipo, *map(
            ctypes.byref, (achou, formato, quantos, resto, dados))) or not dados.value:
        return b""
    texto = ctypes.string_at(dados.value, quantos.value * (8 if formato.value == 32 else 1))
    X.XFree(dados)
    return texto


def embaixo():
    try:
        with open(os.path.expanduser("~/.config/kit-visual.json")) as arq:
            return json.load(arq).get("posicao") in ("windows", "barra-embaixo")
    except (OSError, ValueError, AttributeError):
        return False


def principal():
    trava = open(os.environ.get("XDG_RUNTIME_DIR", "/tmp") + "/kit-ao-passar", "w")
    try:
        fcntl.flock(trava, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return 0  # já está ligado
    tela = X.XOpenDisplay(None)
    if not tela:
        return 1
    X.XSetErrorHandler(ignorar)
    signal.signal(signal.SIGCHLD, signal.SIG_IGN)  # ninguém espera o que o mandar() abre
    raiz, evento = X.XDefaultRootWindow(tela), (ctypes.c_long * 24)()
    lista = X.XInternAtom(tela, b"_NET_CLIENT_LIST", 0)
    X.XSelectInput(tela, raiz, 1 << 22)  # avisa quando uma janela abre ou fecha: a barra é religada de vez em quando
    windows = TeclaWindows(tela, raiz)

    def procurar_barra():
        bruto = propriedade(tela, raiz, b"_NET_CLIENT_LIST", 33)  # 33 = WINDOW, 31 = STRING
        for n in range(0, len(bruto), 8):
            janela = int.from_bytes(bruto[n:n + 8], sys.byteorder) & 0xffffffff
            if b"xfce4-panel" in propriedade(tela, janela, b"WM_CLASS", 31).lower():
                X.XSelectInput(tela, janela, 1 << 4 | 1 << 5)
        X.XSync(tela, 0)

    def no_botao():
        """Está no botão? E tem algum botão do mouse apertado?"""
        x, y, apertados = mouse(tela, raiz)
        perto = y >= X.XDisplayHeight(tela, 0) - 48 if embaixo() else y < 40
        return perto and x >= X.XDisplayWidth(tela, 0) - PONTA, bool(apertados & 0x1f00)

    procurar_barra()
    dentro, desde, pronto = False, 0.0, True
    while True:
        if not X.XPending(tela):
            select.select([X.XConnectionNumber(tela)], [], [], 0.12 if dentro else None)
        while X.XPending(tela):
            X.XNextEvent(tela, evento)
            tipo = evento[0] & 0xffffffff
            if tipo == GERAL:
                windows.aviso(evento)
            elif tipo == MUDOU and evento[5] & 0xffffffff == lista:
                procurar_barra()
            elif tipo in (ENTRAR, SAIR):
                dentro = tipo == ENTRAR
                if not dentro:
                    desde, pronto = 0.0, True
        if not dentro:
            continue
        em_cima, apertado = no_botao()
        if not em_cima:
            desde, pronto = 0.0, True
        elif apertado:
            pronto = False  # clicou: o próprio botão cuida disso
        elif pronto:
            desde = desde or time.monotonic()
            if time.monotonic() - desde >= PARADO:
                pronto = False  # só abre de novo depois que o mouse sair
                mandar("gapplication", "action", "br.kit.CentralRapida", "passar")


if __name__ == "__main__":
    sys.exit(principal())
