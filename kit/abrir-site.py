#!/usr/bin/python3 -I
"""Abre YouTube, Word e PowerPoint sem encher a tela de Firefox. É o que os ícones deles chamam.

  abrir-site.py youtube|word|powerpoint

1. O site já está aberto: vai para a janela e a aba dele. Quem sabe quais abas existem é o arquivo em que o Firefox guarda
   a sessão, de 15 em 15 segundos.
2. Não está: abre uma aba nova na janela que já existe.
3. Sem internet, Word e PowerPoint abrem o programa parecido que funciona sem ela.
Um segundo clique enquanto o primeiro ainda trabalha não faz nada: num HD lento o Firefox demora, e a pessoa clica de novo.
Se algo der errado no caminho, abre a aba nova. Usa só a libX11 e a libXtst, para responder na hora, e sai em seguida.
"""
import contextlib
import ctypes
import fcntl
import glob
import importlib.util
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time

SITES = {  # endereço, título da janela quando não dá para confundir, programa para quando não há internet
    "youtube": ("https://www.youtube.com/", r"(^|[)-] )YouTube$", None),
    "word": ("https://word.cloud.microsoft/", None, "--writer"),
    "powerpoint": ("https://powerpoint.cloud.microsoft/", None, "--impress"),
}
ENTRAR = re.compile(r"https://login\.(live|microsoftonline)\.com/")  # enquanto a pessoa não entra na conta, a aba do Word fica neste endereço
PERFIS = ("~/.mozilla/firefox/*/", "~/.config/mozilla/firefox/*/")  # lugar antigo e lugar novo
FIM = " — Mozilla Firefox"
PACIENCIA = 45  # segundos esperando a janela do Firefox aparecer
ALT, CTRL, DESCE = 0xffe9, 0xffe3, 0xff56  # Alt_L, Control_L, Page_Down

guia = importlib.util.spec_from_file_location("ao_passar", os.path.dirname(os.path.abspath(__file__)) + "/ao-passar.py")
base = importlib.util.module_from_spec(guia)
guia.loader.exec_module(base)
X, P, U, I = base.X, base.P, base.U, base.I
X.XSendEvent.argtypes = (P, U, I, ctypes.c_long, P)


# ---------- o que está aberto ----------
def ligado():
    """Pastas dos perfis que um Firefox está usando agora. A trava deles aponta para o número do processo."""
    pastas = []
    for perfil in PERFIS:
        for trava in glob.glob(os.path.expanduser(perfil) + "lock"):
            numero = os.readlink(trava).rpartition("+")[2]
            if numero.isdigit() and os.path.exists("/proc/" + numero):
                pastas.append(os.path.dirname(trava))
    return pastas


def janelas(tela, raiz, todas=False):
    """[(janela, título da aba da frente)] do Firefox, da que está por cima para a de baixo. As privativas só com todas."""
    lista, bruto = [], base.propriedade(tela, raiz, b"_NET_CLIENT_LIST_STACKING", 0)
    for n in range(0, len(bruto), 8):
        janela = int.from_bytes(bruto[n:n + 8], sys.byteorder) & 0xffffffff
        if b"firefox" in base.propriedade(tela, janela, b"WM_CLASS", 0).lower():
            nome = titulo(tela, janela)
            if todas or nome is not None:
                lista.insert(0, (janela, nome))
    return lista


def titulo(tela, janela):
    nome = base.propriedade(tela, janela, b"_NET_WM_NAME", 0).decode("utf-8", "replace")
    return "" if nome == FIM[3:] else nome[:-len(FIM)] if nome.endswith(FIM) else None


def sessao(pasta):
    """As janelas que o Firefox guardou, cada uma com as abas dela. O arquivo é lz4 com um cabeçalho da Mozilla."""
    with open(pasta + "/sessionstore-backups/recovery.jsonlz4", "rb") as arq:
        bruto = arq.read()
    tamanho = int.from_bytes(bruto[8:12], "little")
    if bruto[:8] != b"mozLz40\0" or tamanho > 64 << 20:
        return []
    inteiro = ctypes.create_string_buffer(tamanho)
    if ctypes.CDLL("liblz4.so.1").LZ4_decompress_safe(bruto[12:], inteiro, len(bruto) - 12, tamanho) != tamanho:
        return []
    return [janela for janela in json.loads(inteiro.raw)["windows"] if not janela.get("isPrivate")]


def paginas(aba):
    """A página que a aba mostra e todas as que ela já mostrou."""
    todas = aba.get("entries") or [{}]
    return todas[min(aba.get("index") or 1, len(todas)) - 1], todas


def aba_do_site(janela, endereco):
    """(lugar da aba, título), contando de 1 só as que aparecem, ou None. Com várias, a que a pessoa usou por último."""
    abas = [aba for aba in janela["tabs"] if not aba.get("hidden")]
    achadas = []
    for lugar, aba in enumerate(abas, 1):
        pagina, todas = paginas(aba)
        onde, casa = str(pagina.get("url", "")), endereco.split("/")[2]
        # a página de entrar na conta serve se veio deste site: ele está escrito nela, ou é a página de antes na mesma aba
        if onde.startswith(endereco) or ENTRAR.match(onde) and any(casa in str(p.get("url", "")) for p in todas):
            achadas.append((aba.get("lastAccessed", 0), lugar, pagina.get("title", "")))
    return max(achadas)[1:] if achadas else None


def titulo_da_frente(janela):
    return paginas(janela["tabs"][(janela.get("selected") or 1) - 1])[0].get("title", "")


# ---------- ir até lá ----------
def esperar(condicao, segundos):
    fim = time.monotonic() + segundos
    while time.monotonic() < fim:
        if condicao():
            return True
        time.sleep(0.03)
    return False


def trazer(tela, raiz, janela):
    """Para a frente, mesmo se estava minimizada. Diz se chegou."""
    pedido = (ctypes.c_long * 24)(33, 0, 1, 0, janela, X.XInternAtom(tela, b"_NET_ACTIVE_WINDOW", 0), 32, 2)
    X.XSendEvent(tela, raiz, 0, 3 << 19, pedido)
    X.XSync(tela, 0)
    return esperar(lambda: int.from_bytes(base.propriedade(tela, raiz, b"_NET_ACTIVE_WINDOW", 0)[:4], sys.byteorder) == janela, 1.5)


def apertar(tela, *simbolos):
    """Uma combinação de teclas, como se fosse no teclado."""
    teclado = ctypes.CDLL("libXtst.so.6").XTestFakeKeyEvent
    teclado.argtypes = (P, ctypes.c_uint, I, U)
    teclas = [X.XKeysymToKeycode(tela, simbolo) for simbolo in simbolos]
    for tecla in teclas:
        teclado(tela, tecla, 1, 0)
    for tecla in reversed(teclas):
        teclado(tela, tecla, 0, 0)
    X.XSync(tela, 0)


def terminou(tela, raiz):
    """Avisa que já abriu: enquanto isso o mouse mostra que está trabalhando, para a pessoa não clicar de novo."""
    texto = b'remove: ID="%s"\0' % os.fsencode(os.environ.get("DESKTOP_STARTUP_ID", ""))
    for n in range(0, len(texto), 20):  # a combinação do X manda de 20 em 20 letras
        aviso = (ctypes.c_long * 24)(33, 0, 1, 0, raiz, X.XInternAtom(tela, b"_NET_STARTUP_INFO" + (b"" if n else b"_BEGIN"), 0), 8)
        ctypes.memmove(ctypes.byref(aviso, 7 * ctypes.sizeof(ctypes.c_long)), texto[n:n + 20].ljust(20, b"\0"), 20)
        X.XSendEvent(tela, raiz, 0, 1 << 22, aviso)
    X.XSync(tela, 0)


def ir_para(tela, raiz, endereco, padrao):
    """O site já está aberto? Deixa ele na frente e diz que sim."""
    abertas = janelas(tela, raiz)
    for janela, nome in abertas:
        if padrao and re.search(padrao, nome):
            trazer(tela, raiz, janela)
            return True
    for pasta in ligado() if abertas else ():
        guardadas = sessao(pasta)
        for guardada in guardadas:
            aba, frente = aba_do_site(guardada, endereco), titulo_da_frente(guardada)
            # qual das janelas da tela é esta? A que mostra o título da aba da frente; se só há uma, é ela
            minhas = [j for j, nome in abertas if nome == frente] or [j for j, _ in abertas if len(abertas) == len(guardadas) == 1]
            if not aba or not minhas or not trazer(tela, raiz, minhas[0]):
                continue
            lugar, certo = aba
            chegou = lambda: titulo(tela, minhas[0]) == certo or bool(padrao and re.search(padrao, titulo(tela, minhas[0]) or ""))  # noqa: E731
            # duas abas com o mesmo nome, como as de entrar na conta: o título não diz qual delas está na frente
            if sum(paginas(outra)[0].get("title", "") == certo for outra in guardada["tabs"]) == 1 and chegou():
                return True
            # Alt + 1 a 8 vai direto; daí para a frente, de uma em uma, e só depois que a anterior apareceu: em rajada o Firefox perde algumas
            for teclas in [(ALT, ord(str(min(lugar, 8))))] + [(CTRL, DESCE)] * (min(lugar, 60) - 8):
                antes = titulo(tela, minhas[0])
                apertar(tela, *teclas)
                if esperar(lambda: titulo(tela, minhas[0]) != antes, 0.3) and chegou():
                    return True
            if esperar(chegou, 1.5):
                return True
    return False


def sem_internet(endereco):
    """O site não respondeu em 3 segundos: Wi-Fi desligado, ou ligado mas sem internet."""
    respondeu = []

    def tentar():
        with contextlib.suppress(OSError):
            socket.create_connection((endereco.split("/")[2], 443), 3).close()
            respondeu.append(True)

    linha = threading.Thread(target=tentar, daemon=True)  # à parte, porque só achar o endereço do site pode demorar mais que isso
    linha.start()
    linha.join(3)
    return not respondeu


def soltar(*comando):
    subprocess.Popen(comando, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)


def abrir(tela, raiz, endereco, padrao, sem_rede):
    """Diz se é para esperar a janela do Firefox aparecer."""
    if tela:  # clicou de novo enquanto o Firefox ainda abre: espera a janela em vez de chamar outro
        esperar(lambda: janelas(tela, raiz, True) or not ligado(), PACIENCIA)
        if ir_para(tela, raiz, endereco, padrao):
            return False
    if sem_rede and sem_internet(endereco) and shutil.which("libreoffice"):
        soltar("libreoffice", sem_rede)
        soltar("gdbus", "call", "--session", "--dest", "org.freedesktop.Notifications", "--object-path", "/org/freedesktop/Notifications",
               "--method", "org.freedesktop.Notifications.Notify", "Internet", "0", "network-offline", "Sem internet agora",
               "Abri o programa que funciona sem ela. O arquivo fica no notebook.", "[]", "{}", "8000")
        return False
    if not shutil.which("firefox"):
        soltar("xdg-open", endereco)
        return False
    abertas = janelas(tela, raiz) if tela else []
    if abertas:
        trazer(tela, raiz, abertas[0][0])
    soltar("firefox", *["--new-tab"] * bool(ligado()), endereco)  # com ele fechado, --new-tab abriria também uma aba vazia
    return bool(tela) and not abertas


def principal():
    if len(sys.argv) != 2 or sys.argv[1] not in SITES:
        print(__doc__)
        return 1
    endereco, padrao, sem_rede = SITES[sys.argv[1]]
    trava = open(os.environ.get("XDG_RUNTIME_DIR", "/tmp") + "/kit-abrir-" + sys.argv[1], "a+")
    try:
        fcntl.flock(trava, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        return 0  # o clique de antes ainda está abrindo
    trava.seek(0)
    if re.fullmatch(r"[\d.]+", antes := trava.read()) and 0 <= time.monotonic() - float(antes) < 1.5:
        return 0  # clicou duas vezes seguidas
    tela = raiz = None
    try:
        tela = X.XOpenDisplay(None)
        raiz = tela and X.XDefaultRootWindow(tela)
        X.XSetErrorHandler(base.ignorar)  # uma janela pode fechar bem na hora
        esperando = abrir(tela, raiz, endereco, padrao, sem_rede)
    except Exception:  # noqa: BLE001
        soltar("firefox" if shutil.which("firefox") else "xdg-open", *["--new-tab"] * bool(shutil.which("firefox")), endereco)
        esperando = False
    if esperando:
        esperar(lambda: janelas(tela, raiz, True), PACIENCIA)
    if tela and os.environ.get("DESKTOP_STARTUP_ID"):
        terminou(tela, raiz)
    trava.truncate(0)
    trava.write(str(time.monotonic()))
    return 0


if __name__ == "__main__":
    sys.exit(principal())
