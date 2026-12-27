#!/usr/bin/python3 -I
"""Tela de entrada e de bloqueio do kit, no jeito do Windows.

Mostra a hora, e qualquer tecla abre a parte da senha. O teclado numérico já vem ligado e escreve número até com a luz
do Num Lock apagada. O que for digitado enquanto ela ainda carrega não se perde. Entra sem Enter, como no celular:
quando uma senha dá certo, guarda só quantos caracteres ela tem, nunca a senha, e das próximas vezes entra no último.
Sem saber o tamanho, entra quando a pessoa para de digitar.

Quem confere a senha é o LightDM. Se este programa falhar, o kit-tela abre a tela comum no lugar dele.
  tela.py --provar   confere se dá para abrir aqui, sem mostrar nada
"""
import contextlib
import ctypes
import json
import locale
import os
import signal
import subprocess
import sys
import time
import traceback

INICIO = time.monotonic()
signal.alarm(45)  # se travar antes de aparecer, o sistema encerra este programa e o kit-tela abre a tela comum
os.umask(0o077)
os.environ.update(GDK_BACKEND="x11", GDK_CORE_DEVICE_EVENTS="1", NO_AT_BRIDGE="1", GTK_IM_MODULE="gtk-im-context-simple")

# ---------- antes de carregar o resto ----------
# No HD, carregar o GTK leva segundos. O que a pessoa digita nessa hora fica guardado aqui e vai para a senha quando a tela aparece.
PONTEIRO, TEXTO, SIM = ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int


class Biblioteca:
    def __init__(self, arquivo, prefixo, **funcoes):
        abertas = ctypes.CDLL(arquivo)
        for nome, (volta, *entradas) in funcoes.items():
            funcao = getattr(abertas, prefixo + nome)
            funcao.restype, funcao.argtypes = volta, entradas
            setattr(self, nome, funcao)


X = Biblioteca(
    "libX11.so.6", "X", OpenDisplay=(PONTEIRO, TEXTO), CloseDisplay=(SIM, PONTEIRO), SetErrorHandler=(PONTEIRO, PONTEIRO),
    kbKeysymToModifiers=(ctypes.c_uint, PONTEIRO, ctypes.c_ulong), kbLockModifiers=(SIM, PONTEIRO, *[ctypes.c_uint] * 3),
    DefaultRootWindow=(ctypes.c_ulong, PONTEIRO), DefaultDepth=(SIM, PONTEIRO, SIM), DefaultGC=(PONTEIRO, PONTEIRO, SIM),
    CreatePixmap=(ctypes.c_ulong, PONTEIRO, ctypes.c_ulong, *[ctypes.c_uint] * 3),
    CopyArea=(SIM, PONTEIRO, ctypes.c_ulong, ctypes.c_ulong, PONTEIRO, SIM, SIM, ctypes.c_uint, ctypes.c_uint, SIM, SIM),
    SelectInput=(SIM, PONTEIRO, ctypes.c_ulong, ctypes.c_long), Sync=(SIM, PONTEIRO, SIM), Pending=(SIM, PONTEIRO),
    NextEvent=(SIM, PONTEIRO, PONTEIRO), LookupString=(SIM, PONTEIRO, PONTEIRO, SIM, PONTEIRO, PONTEIRO),
    SetWindowBackgroundPixmap=(SIM, PONTEIRO, ctypes.c_ulong, ctypes.c_ulong), ClearWindow=(SIM, PONTEIRO, ctypes.c_ulong),
    InternAtom=(ctypes.c_ulong, PONTEIRO, TEXTO, SIM), SetCloseDownMode=(SIM, PONTEIRO, SIM),
    ChangeProperty=(SIM, PONTEIRO, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong, SIM, SIM, PONTEIRO, SIM))


def ligar_num_lock(tela):
    num_lock = X.kbKeysymToModifiers(tela, 0xFF7F)
    X.kbLockModifiers(tela, 0x100, num_lock, num_lock)  # 0x100 = o teclado principal
    X.Sync(tela, 0)


def teclas_guardadas(tela):
    """O código de cada tecla apertada antes de a janela existir. Nunca escreva isto em registro nenhum: é a senha."""
    evento, codigo, texto = (ctypes.c_long * 24)(), ctypes.c_ulong(), ctypes.create_string_buffer(16)
    X.Sync(tela, 0)
    while X.Pending(tela):
        X.NextEvent(tela, evento)
        partes = ctypes.cast(evento, ctypes.POINTER(SIM))
        if partes[0] == 2 and not partes[20] & 12:  # 2 = apertou; 12 = junto com Ctrl ou Alt
            X.LookupString(evento, texto, len(texto), ctypes.byref(codigo), None)
            yield codigo.value


CEDO = None if "--provar" in sys.argv else X.OpenDisplay(None)
if CEDO:
    ligar_num_lock(CEDO)
    X.SelectInput(CEDO, X.DefaultRootWindow(CEDO), 1)  # 1 = quando apertam uma tecla
    X.Sync(CEDO, 0)

import gi  # noqa: E402

for parte in ("Gtk", "Gdk", "GdkX11"):
    gi.require_version(parte, "3.0")
from gi.repository import Gdk, GdkX11, GLib, Gtk  # noqa: E402

AQUI = os.path.dirname(os.path.abspath(__file__))
ESCOLHAS = "/var/lib/kit-visual"  # cor e fundo escolhidos na central
MEMORIA = os.path.expanduser("~/.kit-tela.json")  # na pasta do LightDM: só ele e o administrador leem
PARADA = 30  # segundos sem mexer até voltar para a hora
NUMEROS = {getattr(Gdk, "KEY_KP_" + tecla): numero for tecla, numero in (
    ("Insert", "0"), ("End", "1"), ("Down", "2"), ("Page_Down", "3"), ("Left", "4"),
    ("Begin", "5"), ("Right", "6"), ("Home", "7"), ("Up", "8"), ("Page_Up", "9"))}

# ---------- LightDM ----------


class Elo(ctypes.Structure):
    """Um elo da lista de pessoas do LightDM."""


Elo._fields_ = [("dado", PONTEIRO), ("proximo", ctypes.POINTER(Elo)), ("anterior", PONTEIRO)]


DM = Biblioteca(
    "liblightdm-gobject-1.so.0", "lightdm_",
    greeter_new=(PONTEIRO,), greeter_connect_to_daemon_sync=(SIM, PONTEIRO, PONTEIRO),
    greeter_get_lock_hint=(SIM, PONTEIRO), greeter_get_select_user_hint=(TEXTO, PONTEIRO),
    greeter_authenticate=(SIM, PONTEIRO, TEXTO, PONTEIRO), greeter_respond=(SIM, PONTEIRO, TEXTO, PONTEIRO),
    greeter_get_is_authenticated=(SIM, PONTEIRO), greeter_start_session_sync=(SIM, PONTEIRO, TEXTO, PONTEIRO),
    user_list_get_instance=(PONTEIRO,), user_list_get_users=(ctypes.POINTER(Elo), PONTEIRO),
    user_get_name=(TEXTO, PONTEIRO), user_get_display_name=(TEXTO, PONTEIRO), user_get_image=(TEXTO, PONTEIRO),
    user_get_logged_in=(SIM, PONTEIRO), get_can_suspend=(SIM,), get_can_restart=(SIM,), get_can_shutdown=(SIM,),
    suspend=(SIM, PONTEIRO), restart=(SIM, PONTEIRO), shutdown=(SIM, PONTEIRO))
SINAIS = Biblioteca("libgobject-2.0.so.0", "g_signal_",
                    connect_data=(ctypes.c_ulong, PONTEIRO, TEXTO, PONTEIRO, PONTEIRO, PONTEIRO, SIM))


def ler_memoria():
    try:
        if os.stat("/etc/shadow").st_mtime > os.stat(MEMORIA).st_mtime:
            return {}  # alguma senha foi trocada depois: com o tamanho da velha, a nova entraria pela metade e daria erro
        with open(MEMORIA) as arq:
            dados = json.load(arq)
        return {nome: quantos for nome, quantos in dados.items() if isinstance(quantos, int)}
    except (OSError, ValueError, AttributeError):
        return {}


# ---------- peças da janela ----------
def classe(peca, *nomes):
    for nome in nomes:
        peca.get_style_context().add_class(nome)
    return peca


def rotulo(estilo, texto=""):
    return classe(Gtk.Label(label=texto), estilo)


def botao(texto, acao, estilo=None):
    peca = Gtk.Button(label=texto)
    peca.connect("clicked", lambda *_: acao())
    return classe(peca, estilo) if estilo else peca


def botao_desenho(desenho, nome, acao, estilo):
    peca = botao("", acao, estilo)
    peca.set_image(Gtk.Image.new_from_icon_name(desenho, Gtk.IconSize.LARGE_TOOLBAR))
    peca.set_always_show_image(True)
    peca.get_accessible().set_name(nome)
    return peca


def foto_no_fundo(peca, *arquivos):
    """Põe a primeira foto que abrir como fundo da peça."""
    for arquivo in arquivos:
        if arquivo and os.access(arquivo, os.R_OK):
            estilo = Gtk.CssProvider()
            try:
                estilo.load_from_data(('* { background-image: url("%s"); }' % GLib.filename_to_uri(arquivo)).encode())
            except GLib.Error:
                continue
            peca.get_style_context().add_provider(estilo, Gtk.STYLE_PROVIDER_PRIORITY_USER)
            return


class Tela:
    def __init__(self):
        self.lightdm, self.ligadas = DM.greeter_new(), []
        self.ligar(b"show-prompt", self.pediu, TEXTO, SIM)
        self.ligar(b"show-message", self.dizer, TEXTO, SIM)
        self.ligar(b"authentication-complete", self.conferiu)
        if not DM.greeter_connect_to_daemon_sync(self.lightdm, None):
            sys.exit("Não consegui falar com o LightDM.")
        self.pessoas, self.quem = self.ler_pessoas(), 0
        if not self.pessoas:
            sys.exit("Não achei ninguém para mostrar.")
        pedida = (DM.greeter_get_select_user_hint(self.lightdm) or b"").decode()
        self.quem = next((n for n, pessoa in enumerate(self.pessoas) if pessoa["login"] == pedida), 0)
        self.memoria = ler_memoria()
        self.erros, self.conferindo, self.livre = 0, False, False
        self.relogios = {}  # nome: tarefa marcada para daqui a pouco
        self.montar()
        self.mostrar_pessoa()
        self.arrumar()
        self.janela.show()
        self.focar()
        if DM.greeter_get_lock_hint(self.lightdm):
            # parada na tela de bloqueio, a tela apaga em um minuto e meio
            with contextlib.suppress(OSError):  # sem o xset ela só não apaga
                subprocess.Popen(["xset", "s", "90", "90", "dpms", "90", "90", "90"], stderr=subprocess.DEVNULL)
        self.autenticar()
        self.usar_guardadas()
        GLib.timeout_add(1500, self.registrar, time.monotonic() - INICIO)

    # ---------- conversa com o LightDM ----------
    def ligar(self, sinal, acao, *tipos):
        funcao = ctypes.CFUNCTYPE(None, PONTEIRO, *tipos, PONTEIRO)(lambda _, *dados: acao(*dados[:-1]))
        self.ligadas.append(funcao)  # sem isto o Python joga a função fora
        SINAIS.connect_data(self.lightdm, sinal, ctypes.cast(funcao, PONTEIRO), None, None, 0)

    @staticmethod
    def ler_pessoas():
        pessoas, elo = [], DM.user_list_get_users(DM.user_list_get_instance())
        while elo:
            pessoa = elo.contents.dado
            login = DM.user_get_name(pessoa).decode()
            pessoas.append({"login": login, "nome": (DM.user_get_display_name(pessoa) or b"").decode() or login,
                            "foto": (DM.user_get_image(pessoa) or b"").decode(), "aberta": bool(DM.user_get_logged_in(pessoa))})
            elo = elo.contents.proximo
        return pessoas

    def autenticar(self):
        self.perguntas, self.mandou, self.livre = 0, None, False
        if not DM.greeter_authenticate(self.lightdm, self.pessoas[self.quem]["login"].encode(), None):
            sys.exit("O LightDM não respondeu.")

    def pediu(self, texto, tipo):
        self.perguntas += 1
        if self.perguntas == 1:  # é a senha
            if self.mandou is not None:  # ela digitou antes de o LightDM perguntar
                DM.greeter_respond(self.lightdm, self.mandou.encode(), None)
            return
        self.parar_de_conferir()  # outra pergunta: por exemplo, uma senha nova no lugar da que venceu
        self.campo.set_visibility(tipo == 0)
        self.dizer(texto)
        self.abrir()

    def enviar(self, *_):
        texto = self.campo.get_text()
        if not texto or self.conferindo:
            return
        self.conferindo, self.mandou = True, texto
        self.campo.set_editable(False)
        self.marcar("esperar", 60, lambda: os._exit(1))  # sem resposta nenhuma: abre a tela comum
        self.dizer("Conferindo...")
        if self.perguntas:
            DM.greeter_respond(self.lightdm, texto.encode(), None)

    def parar_de_conferir(self):
        self.conferindo = False
        self.marcar("esperar")
        self.campo.set_text("")
        self.campo.set_editable(True)

    def conferiu(self):
        if not DM.greeter_get_is_authenticated(self.lightdm):
            self.erros += 1
            self.parar_de_conferir()
            self.campo.set_visibility(False)
            self.dizer("Senha errada. Tente de novo." if self.perguntas < 2 else "Não deu certo. Tente de novo.", 1)
            self.autenticar()
        elif not self.perguntas and self.na_capa():  # conta sem senha: entra quando alguém apertar uma tecla
            self.livre = True
        else:
            self.entrar()

    def entrar(self):
        if self.perguntas == 1:
            self.memoria[self.pessoas[self.quem]["login"]] = len(self.mandou)
            try:
                with open(MEMORIA + ".novo", "w") as arq:
                    json.dump(self.memoria, arq)
                os.replace(MEMORIA + ".novo", MEMORIA)
            except OSError:
                pass  # só perde o "entrar sozinha"
        self.dizer("Entrando...")
        signal.alarm(20)  # se travar aqui, o sistema encerra este programa e o kit-tela abre a tela comum
        try:
            self.segurar_fundo()
        except Exception:  # noqa: BLE001 (é só enfeite: a senha já foi aceita, e ela entra mesmo assim)
            traceback.print_exc()
        signal.alarm(0)
        if not DM.greeter_start_session_sync(self.lightdm, None, None):
            sys.exit("O LightDM não abriu a sessão.")

    def segurar_fundo(self):
        """A foto dela e o "Entrando..." continuam na tela até a área de trabalho abrir, em vez de ficar tudo preto."""
        self.paginas.set_transition_type(Gtk.StackTransitionType.NONE)
        self.paginas.set_visible_child_name("senha")
        for peca in self.somem:  # transparente em vez de escondida: o resto não sai do lugar
            peca.set_opacity(0)
        janela = self.janela.get_window()
        janela.process_updates(True)
        self.janela.get_display().sync()  # a cópia é pedida por outra conversa com o X: sem isto ele copiava antes de desenhar
        self.sem_erro = ctypes.CFUNCTYPE(SIM, PONTEIRO, PONTEIRO)(lambda *_: 0)
        X.SetErrorHandler(ctypes.cast(self.sem_erro, PONTEIRO))
        tela = X.OpenDisplay(None)
        if tela:
            raiz, (largura, altura) = X.DefaultRootWindow(tela), self.janela.get_size()
            copia = X.CreatePixmap(tela, raiz, largura, altura, X.DefaultDepth(tela, 0))
            X.CopyArea(tela, GdkX11.X11Window.get_xid(janela), copia, X.DefaultGC(tela, 0), 0, 0, largura, altura, 0, 0)
            X.SetWindowBackgroundPixmap(tela, raiz, copia)
            X.ClearWindow(tela, raiz)
            # quem cuida das janelas abre antes do papel de parede e pinta tudo de preto, a não ser que a cópia esteja anotada aqui
            numero = ctypes.c_ulong(copia)
            X.ChangeProperty(tela, raiz, X.InternAtom(tela, b"_XROOTPMAP_ID", 0), 20, 32, 0, ctypes.byref(numero), 1)  # 20 = PIXMAP
            X.SetCloseDownMode(tela, 1)  # a cópia continua existindo depois que este programa sai
            X.CloseDisplay(tela)

    # ---------- janela ----------
    def montar(self):
        self.janela, tudo = Gtk.Window(title="Tela do kit", decorated=False), Gtk.Overlay()
        self.fundos, frente = Gtk.Fixed(), Gtk.Fixed()
        tudo.add(self.fundos)
        tudo.add_overlay(frente)
        self.frente = frente
        self.paginas = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=150)
        frente.put(self.paginas, 0, 0)

        self.capa = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.hora, self.data, self.canto = rotulo("hora"), rotulo("data"), rotulo("canto")
        self.capa.pack_start(self.hora, False, False, 0)
        self.capa.pack_start(self.data, False, False, 0)
        self.capa.pack_end(rotulo("toque", "Aperte qualquer tecla"), False, False, 56)
        self.paginas.add_named(self.capa, "capa")

        senha = Gtk.Overlay()
        senha.add(Gtk.Box())
        cartao = classe(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, halign=Gtk.Align.CENTER, valign=Gtk.Align.CENTER,
                                margin_bottom=90, width_request=420), "cartao")
        self.foto = classe(Gtk.Box(halign=Gtk.Align.CENTER), "foto")
        self.nome = rotulo("nome")
        self.nome.set_property("ellipsize", 3)
        self.campo = Gtk.Entry(visibility=False, hexpand=True, invisible_char=ord("●"), placeholder_text="Senha",
                               input_purpose=Gtk.InputPurpose.PASSWORD)
        self.campo.connect("changed", self.digitou)
        self.campo.connect("activate", self.enviar)
        self.campo.connect("button-press-event", lambda _, evento: evento.button == 3)  # sem menu de copiar e colar
        linha = classe(Gtk.Box(), "campo")
        linha.pack_start(self.campo, True, True, 0)
        linha.pack_start(botao_desenho("go-next-symbolic", "Entrar", self.enviar, "seta"), False, False, 0)
        self.aviso = rotulo("aviso")
        self.aviso.set_line_wrap(True)
        cartao.pack_start(self.foto, False, False, 0)
        cartao.pack_start(self.nome, False, False, 14)
        cartao.pack_start(linha, False, False, 0)
        cartao.pack_start(self.aviso, False, False, 10)
        outra = botao("Trocar de pessoa", self.outra_pessoa, "outra")
        if len(self.pessoas) > 1:
            cartao.pack_start(outra, False, False, 0)
        self.canto.set_property("margin", 24)
        self.canto.set_halign(Gtk.Align.START)
        self.canto.set_valign(Gtk.Align.END)
        self.acoes = [(nome, acao) for nome, pode, acao in (
            ("Suspender", DM.get_can_suspend, self.suspender),
            ("Reiniciar", DM.get_can_restart, lambda: self.desligar("Reiniciar", DM.restart)),
            ("Desligar", DM.get_can_shutdown, lambda: self.desligar("Desligar", DM.shutdown))) if pode()]
        energia = botao_desenho("system-shutdown-symbolic", "Desligar", self.alternar_menu, "energia")
        energia.set_no_show_all(not self.acoes)
        self.menu = classe(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, no_show_all=True, margin_bottom=88), "menu")
        for peca in (energia, self.menu):
            peca.set_halign(Gtk.Align.END)
            peca.set_valign(Gtk.Align.END)
            peca.set_margin_end(28)
        energia.set_margin_bottom(24)
        for peca in (cartao, self.canto, energia, self.menu):
            senha.add_overlay(peca)
        self.somem = linha, outra, self.canto, energia, self.menu  # na hora de entrar
        self.paginas.add_named(senha, "senha")

        self.janela.add(tudo)
        self.janela.add_events(Gdk.EventMask.BUTTON_PRESS_MASK | Gdk.EventMask.POINTER_MOTION_MASK)
        self.janela.connect("key-press-event", self.apertou)
        self.janela.connect("button-press-event", self.clicou)
        self.janela.connect("motion-notify-event", lambda *_: self.mexeu())
        self.janela.connect("map-event", lambda *_: signal.alarm(0) and False)  # apareceu: não precisa mais da reserva
        self.janela.connect("delete-event", lambda *_: True)
        self.janela.get_screen().connect("monitors-changed", self.arrumar)
        tudo.show_all()
        self.passar_hora()
        GLib.timeout_add_seconds(2, self.passar_hora)

    def arrumar(self, *_):
        """Um fundo em cada tela ligada; a senha fica na principal."""
        tela = Gdk.Display.get_default()
        areas = [tela.get_monitor(n).get_geometry() for n in range(tela.get_n_monitors())]
        for velho in self.fundos.get_children():
            velho.destroy()
        for area in areas:
            fundo = classe(Gtk.Box(width_request=area.width, height_request=area.height), "fundo")
            foto_no_fundo(fundo, ESCOLHAS + "/fundo.png")
            self.fundos.put(fundo, area.x, area.y)
        self.fundos.show_all()
        principal = (tela.get_primary_monitor() or tela.get_monitor(0)).get_geometry()
        self.paginas.set_size_request(principal.width, principal.height)
        self.capa.set_margin_top(principal.height // 8)
        self.frente.move(self.paginas, principal.x, principal.y)
        self.janela.move(0, 0)
        self.janela.resize(max(a.x + a.width for a in areas), max(a.y + a.height for a in areas))

    def focar(self):
        janela = self.janela.get_window()
        janela.set_cursor(Gdk.Cursor.new_from_name(self.janela.get_display(), "default"))
        janela.focus(Gdk.CURRENT_TIME)  # aqui não há gerenciador de janelas para fazer isto

    def usar_guardadas(self):
        if not CEDO:
            return
        self.janela.get_display().sync()  # daqui em diante as teclas já chegam na janela
        letras = []
        for codigo in teclas_guardadas(CEDO):
            letra = NUMEROS.get(codigo) or chr(Gdk.keyval_to_unicode(codigo))
            if codigo == Gdk.KEY_BackSpace:
                del letras[-1:]
            elif letra.isprintable() and not letra.isspace():
                letras.append(letra)
        ligar_num_lock(CEDO)
        X.CloseDisplay(CEDO)
        if letras:
            self.abrir()
            for letra in letras:
                self.escrever(letra)

    def registrar(self, demora):
        """Para descobrir depois por que não aceitou a senha. Só o estado da tela, nunca o que foi digitado."""
        numeros = Gdk.Keymap.get_for_display(self.janela.get_display()).get_num_lock_state()
        print("kit-tela: aberta em %.1f s, teclado nela: %s, num lock: %s" % (
            demora, *("sim" if x else "não" for x in (self.janela.is_active(), numeros))), file=sys.stderr, flush=True)
        return False

    def passar_hora(self):
        hora, data = time.strftime("%H:%M"), time.strftime("%A, %d de %B")
        if self.hora.get_text() != hora or self.data.get_text() != data:
            self.hora.set_text(hora)
            self.data.set_text(data)
            self.canto.set_text(hora + "\n" + data)
        return True

    def marcar(self, nome, segundos=0, acao=None):
        """Marca uma tarefa para daqui a pouco no lugar da anterior com o mesmo nome. Sem ação, só desmarca."""
        if nome in self.relogios:
            GLib.source_remove(self.relogios.pop(nome))

        def fazer():
            del self.relogios[nome]
            acao()
            return False

        if acao:
            self.relogios[nome] = GLib.timeout_add(int(segundos * 1000), fazer)

    # ---------- o que ela faz ----------
    def na_capa(self):
        return self.paginas.get_visible_child_name() == "capa"

    def mexeu(self):
        if not self.na_capa():
            self.marcar("parada", PARADA, self.fechar)

    def abrir(self):
        if self.livre:
            self.entrar()
            return
        self.paginas.set_visible_child_name("senha")
        self.campo.grab_focus_without_selecting()
        self.mexeu()

    def fechar(self):
        if self.conferindo:
            self.mexeu()
            return
        self.menu.hide()
        self.campo.set_text("")
        self.campo.set_visibility(False)
        self.dizer("")
        self.erros = 0
        self.paginas.set_visible_child_name("capa")
        if self.perguntas > 1:  # parou no meio de outra pergunta: começa de novo
            self.autenticar()

    def apertou(self, _, evento):
        letra = NUMEROS.get(evento.keyval)
        numero_apagado = bool(letra)
        if not letra and not evento.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK):
            letra = chr(Gdk.keyval_to_unicode(evento.keyval))
        serve = bool(letra) and letra.isprintable() and not letra.isspace()
        if self.na_capa():
            self.abrir()
            if serve:  # o primeiro número já conta
                self.escrever(letra)
            return True
        self.mexeu()
        if evento.keyval == Gdk.KEY_Escape:
            self.menu.hide() if self.menu.get_visible() else self.fechar()
            return True
        if serve and (numero_apagado or not self.campo.has_focus()):
            self.menu.hide()
            self.escrever(letra)
            return True
        return False

    def escrever(self, letra):
        if self.conferindo:
            return
        if not self.campo.has_focus():
            self.campo.grab_focus_without_selecting()
            self.campo.set_position(-1)
        self.campo.delete_selection()
        lugar = self.campo.get_position()
        self.campo.insert_text(letra, lugar)
        self.campo.set_position(lugar + 1)

    def clicou(self, *_):
        self.menu.hide()
        if self.na_capa():
            self.abrir()
        else:
            self.mexeu()
        return False

    def digitou(self, *_):
        quantos, sabe = len(self.campo.get_text()), self.memoria.get(self.pessoas[self.quem]["login"], 0)
        self.marcar("entrar")
        if not quantos or self.perguntas > 1:
            return
        self.dizer("")
        if quantos == sabe and not self.erros:
            self.enviar()
        elif quantos == sabe:  # já errou: espera um instante, porque a senha pode ter ficado mais comprida
            self.marcar("entrar", 0.9, self.enviar)
        elif quantos < sabe:
            self.marcar("entrar", 4, lambda: self.dizer("Já terminou? Aperte Enter."))
        elif quantos >= 4:  # não sabe o tamanho: entra quando ela parar. A cada erro, dá mais tempo
            self.marcar("entrar", (1.5, 3, 6)[min(self.erros, 2)], self.enviar)

    def dizer(self, texto, tipo=0):
        texto = texto.decode(errors="replace") if isinstance(texto, bytes) else texto or ""
        self.aviso.set_text(texto)
        estilo = self.aviso.get_style_context()
        (estilo.add_class if texto and tipo else estilo.remove_class)("erro")

    def mostrar_pessoa(self):
        pessoa = self.pessoas[self.quem]
        self.nome.set_text(pessoa["nome"])
        self.dizer("")
        foto_no_fundo(self.foto, pessoa["foto"], AQUI + "/pessoa.png")

    def outra_pessoa(self):
        if not self.conferindo:
            self.quem = (self.quem + 1) % len(self.pessoas)
            self.erros = 0
            self.campo.set_text("")
            self.mostrar_pessoa()
            self.autenticar()
            self.campo.grab_focus_without_selecting()

    # ---------- desligar ----------
    def alternar_menu(self):
        if self.menu.get_visible():
            self.menu.hide()
            return
        self.preencher_menu(*[botao(nome, acao) for nome, acao in self.acoes])

    def preencher_menu(self, *pecas):
        for velha in self.menu.get_children():
            velha.destroy()
        for peca in pecas:
            peca.show_all()
            self.menu.pack_start(peca, False, False, 0)
        self.menu.show()

    def suspender(self):
        self.fechar()
        DM.suspend(None)

    def desligar(self, nome, acao):
        if not any(pessoa["aberta"] for pessoa in self.pessoas):
            acao(None)
            return
        texto = Gtk.Label(label="Há coisa aberta.\nO que não foi salvo se perde.", margin=10)
        self.preencher_menu(texto, botao(nome + " mesmo assim", lambda: acao(None)), botao("Cancelar", self.menu.hide))


def quebrou(*erro):
    """Qualquer erro encerra este programa, e o kit-tela abre a tela comum."""
    traceback.print_exception(*erro)
    sys.stderr.flush()
    os._exit(1)


def principal():
    if "--provar" in sys.argv:
        return 0  # chegou aqui: achou o Python, o GTK e as funções do LightDM
    sys.excepthook = quebrou
    sys.unraisablehook = lambda erro: quebrou(erro.exc_type, erro.exc_value, erro.exc_traceback)  # erro dentro de um aviso do LightDM
    for lingua in ("", "pt_BR.UTF-8", "C.UTF-8"):
        try:
            locale.setlocale(locale.LC_ALL, lingua)
            break
        except locale.Error:
            pass
    if not Gtk.init_check()[0]:
        sys.exit("Sem tela.")
    for tecla in (Gdk.KEY_i, Gdk.KEY_d):  # tira o atalho das ferramentas de programador do GTK
        Gtk.binding_entry_remove(Gtk.BindingSet.find("GtkWindow"), tecla, Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.SHIFT_MASK)
    ajustes = Gtk.Settings.get_default()
    ajustes.set_property("gtk-theme-name", "Adwaita")
    ajustes.set_property("gtk-application-prefer-dark-theme", True)
    ajustes.set_property("gtk-icon-theme-name", "Adwaita")
    ajustes.set_property("gtk-font-name", "Ubuntu, Sans 11")
    for prioridade, arquivo in enumerate((AQUI + "/tela.css", ESCOLHAS + "/cor.css")):
        estilo = Gtk.CssProvider()
        try:
            estilo.load_from_path(arquivo)
        except GLib.Error as erro:
            print("Estilo com problema: %s" % erro.message, file=sys.stderr)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), estilo, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + prioridade)
    Tela()
    Gtk.main()
    return 1


if __name__ == "__main__":
    sys.exit(principal())
