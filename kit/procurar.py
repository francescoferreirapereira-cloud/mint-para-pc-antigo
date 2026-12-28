#!/usr/bin/python3 -I
"""Acha arquivos pelo nome: nas pastas da pessoa, nos pen drives e na lixeira. O menu abre esta janela com o que a pessoa digitou.

  procurar.py [PALAVRAS]    do menu elas chegam como num endereço da internet (%C3%A1gua)
  procurar.py --provar      monta a janela sem mostrar; o atualizador usa antes de trocar de versão

Lê só os nomes, uma vez, ao abrir. Não guarda lista no HD nem fica na memória depois de fechar.
"""
import collections
import contextlib
import datetime
import importlib.util
import itertools
import os
import shutil
import sys
import threading
import unicodedata
import urllib.parse

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")  # sem isto, onde também existe o GTK 4 ele pega o Gdk errado e a janela não abre
from gi.repository import Gdk, Gio, GLib, Gtk, Pango  # noqa: E402

AQUI = os.path.dirname(os.path.abspath(__file__))
guia = importlib.util.spec_from_file_location("nucleo", AQUI + "/central-rapida.py")
nucleo = importlib.util.module_from_spec(guia)
guia.loader.exec_module(nucleo)
if not hasattr(nucleo, "area_livre"):  # a pessoa voltou para a versão 5, que não tem esta janela: abre as pastas, que têm a lupa
    os.execvp("thunar", ["thunar", os.path.expanduser("~")])

CASA = os.path.expanduser("~")
LIXEIRA = CASA + "/.local/share/Trash/files"
PENDRIVES = "/media/" + GLib.get_user_name()
NO_MAXIMO = 60000  # nomes lidos: mais que isto pesaria na memória
MOSTRA = 40
ULTIMOS = 12
MESES = "jan fev mar abr mai jun jul ago set out nov dez".split()

CSS = """
@define-color placeholder_text_color mix({texto2}, {controle}, .12);
window.procurar, window.procurar > decoration { background-color: {ceu}; }
.procurar label { color: {texto}; text-shadow: none; }
.procurar viewport, .procurar scrolledwindow, .procurar list { background-color: transparent; border: none; }
.procurar entry { background-image: none; background-color: {controle}; border: 1px solid {borda}; border-radius: 12px; color: {texto}; box-shadow: none;
  min-height: 44px; padding: 0 14px; font-size: 16px; caret-color: {texto}; }
.procurar entry:focus { border-color: {claro}; }
.procurar entry image { color: {texto2}; }
.procurar entry selection { background-color: {destaque}; color: #ffffff; }
.procurar row { background-color: {controle}; background-image: none; border: 1px solid {bloco}; border-radius: 12px; padding: 7px 8px 7px 14px; margin-bottom: 8px;
  outline-color: {claro}; outline-style: solid; outline-width: 2px; outline-offset: -2px; -gtk-outline-radius: 12px; }
.procurar row:hover { background-color: {passou}; }
.procurar .nome { font-weight: 600; font-size: 14px; }
.procurar .dica { font-size: 12px; color: {texto2}; }
.procurar button.acao { background-image: none; background-color: {bloco2}; border: none; box-shadow: none; text-shadow: none; border-radius: 9px; padding: 0 12px; min-height: 32px;
  outline-color: {claro}; outline-style: solid; outline-width: 2px; outline-offset: -2px; -gtk-outline-radius: 9px; }
.procurar button.acao label { font-size: 13px; }
.procurar button.acao:hover { background-color: {borda}; }
.procurar scrollbar { background-color: transparent; border: none; }
.procurar scrollbar slider { background-color: {trilho}; border: none; border-radius: 4px; min-width: 6px; min-height: 40px; }
"""


def simples(texto):
    """Sem acento e em minúsculas: água e agua são a mesma coisa."""
    return "".join(c for c in unicodedata.normalize("NFD", texto.lower()) if not unicodedata.combining(c))


def nomes(raizes):
    """(nome simples, caminho, é pasta?) de tudo, o mais perto da entrada primeiro. O que começa com ponto é do sistema."""
    fila = collections.deque(raizes)
    while fila:
        try:
            with os.scandir(fila.popleft()) as itens:
                for item in itens:
                    if item.name.startswith("."):
                        continue
                    pasta = item.is_dir(follow_symlinks=False)
                    if pasta:
                        fila.append(item.path)
                    yield simples(item.name), item.path, pasta
        except OSError:  # pasta sem permissão, ou pen drive tirado agora
            continue


def achar(todos, texto):
    """Os que têm todas as palavras no nome; se não houver, os que têm uma no nome e as outras na pasta. Os que começam
    com o que a pessoa escreveu vêm antes, e depois os mais novos."""
    palavras = simples(texto).split()
    if not palavras:
        return []
    achados = [item for item in todos if all(palavra in item[0] for palavra in palavras)]
    if not achados and len(palavras) > 1:
        achados = [item for item in todos if any(palavra in item[0] for palavra in palavras)
                   and all(palavra in simples(item[1]) for palavra in palavras)]

    def ordem(item):
        try:
            quando = os.stat(item[1]).st_mtime
        except OSError:
            quando = 0
        return item[1].startswith(LIXEIRA), not item[0].startswith(palavras[0]), -quando

    return sorted(itertools.islice(achados, 500), key=ordem)


def ultimos():
    """Os últimos arquivos que a pessoa abriu ou baixou, para a janela não abrir vazia. Quem anota são os programas, para o Mint inteiro."""
    achados = []
    for item in sorted(Gtk.RecentManager.get_default().get_items(), key=lambda item: item.get_modified(), reverse=True):
        caminho = Gio.File.new_for_uri(item.get_uri()).get_path() or ""
        if caminho.startswith((CASA + "/", PENDRIVES + "/")) and "/." not in caminho and os.path.exists(caminho):
            achados.append((simples(os.path.basename(caminho)), caminho, os.path.isdir(caminho)))
            if len(achados) == ULTIMOS:
                break
    return achados


def anotacao(caminho):
    """Onde o sistema guardou de onde veio este arquivo da lixeira."""
    return "%s/info/%s.trashinfo" % (os.path.dirname(LIXEIRA), os.path.basename(caminho))


def veio_de(caminho):
    """O lugar em que um arquivo da lixeira estava. "" para os outros, e para o que está dentro de uma pasta apagada."""
    if os.path.dirname(caminho) != LIXEIRA:
        return ""
    try:
        with open(anotacao(caminho), encoding="utf-8") as arq:
            lugar = next((linha[5:].strip() for linha in arq if linha.startswith("Path=")), "")
    except (OSError, ValueError):
        return ""
    return urllib.parse.unquote(lugar) if lugar.startswith("/") else ""


def restaurar(caminho):
    """Devolve ao lugar de antes e diz onde ficou. Se já houver outro com o mesmo nome lá, os dois ficam."""
    destino = veio_de(caminho)
    nome, fim = os.path.splitext(destino)
    for n in itertools.count(2):
        if not os.path.lexists(destino):
            break
        destino = "%s (%d)%s" % (nome, n, fim)
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    shutil.move(caminho, destino)
    with contextlib.suppress(OSError):
        os.remove(anotacao(caminho))
    return destino


def onde(caminho):
    """A pasta, do jeito que a pessoa vê: Documentos › Escola."""
    pasta = os.path.dirname(caminho)
    for raiz, nome in ((LIXEIRA, "Lixeira"), (CASA, ""), (PENDRIVES, "")):
        if pasta == raiz or pasta.startswith(raiz + "/"):
            return " › ".join([nome] * bool(nome) + [p for p in pasta[len(raiz):].split("/") if p]) or "Pasta pessoal"
    return pasta


def quando(caminho):
    try:
        dia = datetime.datetime.fromtimestamp(os.stat(caminho).st_mtime)
    except (OSError, OverflowError, ValueError):
        return ""
    faz = (datetime.date.today() - dia.date()).days
    if faz in (0, 1):
        return ("hoje, " if faz == 0 else "ontem, ") + dia.strftime("%H:%M")
    return "%d de %s" % (dia.day, MESES[dia.month - 1]) + ("" if dia.year == datetime.date.today().year else " de %d" % dia.year)


def rotulo(texto, *classes):
    peca = Gtk.Label(label=texto, xalign=0, ellipsize=Pango.EllipsizeMode.MIDDLE)
    for nome in classes:
        peca.get_style_context().add_class(nome)
    return peca


class Janela(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Procurar arquivos")
        with contextlib.suppress(OSError, GLib.Error, AttributeError), open(AQUI + "/icones/procurar.svg", encoding="utf-8") as desenho:
            self.set_icon(nucleo.pintura(desenho.read()))  # numa volta para a versão 6 ela não existe
        ajustes, estilo = nucleo.ler_ajustes(), Gtk.CssProvider()
        estilo.load_from_data(nucleo.pintar(CSS, nucleo.paleta(ajustes["cor"], bool(ajustes.get("claro")))).encode())
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), estilo, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
        self.get_style_context().add_class("procurar")
        area, letras = nucleo.area_livre(), nucleo.letras()
        self.set_default_size(min(int(680 * letras), area.width - 40), min(int(520 * letras), area.height - 80))
        self.set_position(Gtk.WindowPosition.CENTER)
        self.connect("key-press-event", self.tecla)
        self.connect("notify::is-active", lambda *_: self.is_active() and self.ler())
        self.todos, self.ultimos, self.lendo, self.outra, self.espera, self.aviso = None, ultimos(), False, False, 0, ""

        tudo = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, margin=18)
        self.campo = Gtk.SearchEntry(placeholder_text="Um pedaço do nome do arquivo")
        self.campo.get_accessible().set_name("Procurar arquivos")
        self.campo.connect("changed", lambda *_: self.daqui_a_pouco())
        self.campo.connect("activate", lambda *_: self.primeiro())
        self.campo.connect("icon-release", lambda *_: self.campo.grab_focus_without_selecting())  # o X apagava, e o teclado ficava na lista
        tudo.pack_start(self.campo, False, False, 0)
        self.recado = rotulo("", "dica")
        self.recado.set_ellipsize(Pango.EllipsizeMode.NONE)
        self.recado.set_line_wrap(True)
        tudo.pack_start(self.recado, False, False, 0)
        self.lista = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.lista.connect("row-activated", lambda _, linha: self.abrir(linha))
        rolo = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        rolo.add(self.lista)
        tudo.pack_start(rolo, True, True, 0)
        self.add(tudo)
        tudo.show_all()

    def ler(self, mudou=False):
        """Fora da janela, para ela abrir na hora. Lê de novo quando a pessoa volta para cá: pode ter salvado ou apagado algum.
        mudou: foi aqui mesmo, então o que está sendo lido agora já não vale."""
        self.outra = self.lendo and (self.outra or mudou)
        if not self.lendo:
            self.lendo = True
            threading.Thread(target=self.listar, daemon=True).start()

    def listar(self):
        GLib.idle_add(self.leu, list(itertools.islice(nomes([CASA, PENDRIVES, LIXEIRA]), NO_MAXIMO)))

    def leu(self, todos):
        antes, self.lendo = (self.todos, self.ultimos), False
        self.todos, self.ultimos = todos, ultimos()
        if self.outra:
            self.ler()
        elif antes != (self.todos, self.ultimos):  # refazer uma lista igual tiraria a linha de baixo do mouse
            self.mostrar()

    def daqui_a_pouco(self):
        """Espera a pessoa parar de digitar."""
        self.aviso = ""
        if self.espera:
            GLib.source_remove(self.espera)
        self.espera = GLib.timeout_add(150, self.mostrar)

    def primeiro(self):
        """Enter abre o primeiro da lista. Se a pessoa digitou depressa, a lista ainda era a de antes."""
        if self.espera:
            GLib.source_remove(self.espera)
            self.mostrar()
        if self.campo.get_text().strip():
            self.abrir(self.lista.get_row_at_index(0))

    def mostrar(self):
        self.espera = 0
        for linha in self.lista.get_children():
            linha.destroy()
        texto = self.campo.get_text().strip()
        achados = achar(self.todos or [], texto) if texto else self.ultimos
        for _, caminho, pasta in achados[:MOSTRA]:
            self.lista.add(self.linha(caminho, pasta))
        self.lista.show_all()
        self.recado.set_text(self.aviso or (
            "Escreva um pedaço do nome. Procuro nas suas pastas, nos pen drives e na lixeira." + "\nEstes são os últimos que você usou:" * bool(achados) if not texto else
            "Procurando…" if self.todos is None else
            "Não achei nenhum arquivo com esse nome. Tente só um pedaço dele." if not achados else
            "Os %d primeiros. Escreva mais um pedaço do nome para chegar mais perto." % MOSTRA if len(achados) > MOSTRA else
            "Achei 1" if len(achados) == 1 else "Achei %d" % len(achados)))
        return False

    def linha(self, caminho, pasta):
        linha = Gtk.ListBoxRow()
        linha.caminho, era = caminho, veio_de(caminho)
        dentro = Gtk.Box(spacing=13)
        tipo = "inode/directory" if pasta else Gio.content_type_guess(caminho, None)[0]
        dentro.pack_start(Gtk.Image.new_from_gicon(Gio.content_type_get_icon(tipo), Gtk.IconSize.DND), False, False, 0)
        textos = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER, spacing=1)
        textos.pack_start(rotulo(os.path.basename(caminho), "nome"), False, False, 0)
        textos.pack_start(rotulo(" · ".join(parte for parte in (
            onde(caminho), era and "estava em " + onde(era), quando(caminho)) if parte), "dica"), False, False, 0)
        dentro.pack_start(textos, True, True, 0)
        nome, acao = ("Restaurar", self.trazer) if era else ("Ver na pasta", self.na_pasta)
        if era or not caminho.startswith(LIXEIRA):
            botao = Gtk.Button(label=nome, valign=Gtk.Align.CENTER)
            botao.get_style_context().add_class("acao")
            botao.connect("clicked", lambda _: self.sumiu(caminho) or acao(caminho))
            dentro.pack_end(botao, False, False, 0)
        linha.add(dentro)
        return linha

    def lancar(self, endereco):
        try:
            Gio.AppInfo.launch_default_for_uri(endereco, Gdk.Display.get_default().get_app_launch_context())
        except GLib.Error:
            self.recado.set_text("Não há um programa para abrir este arquivo.")

    def sumiu(self, caminho):
        if os.path.lexists(caminho):
            return False
        self.recado.set_text("Este arquivo não está mais aí. Procurando de novo…")
        self.ler(True)
        return True

    def abrir(self, linha):
        if not linha or self.sumiu(linha.caminho):
            return
        era = veio_de(linha.caminho)
        if era:  # de lá nada abre
            self.recado.set_text("Este está na lixeira. Clique em Restaurar, e ele volta para %s." % onde(era))
        elif linha.caminho.startswith(LIXEIRA):
            Gio.Subprocess.new(["thunar", "trash:///"], Gio.SubprocessFlags.NONE)
        else:
            self.lancar(Gio.File.new_for_path(linha.caminho).get_uri())

    def trazer(self, caminho):
        try:
            self.aviso = "Pronto, voltou para %s." % onde(restaurar(caminho))
        except OSError:
            self.aviso = "Não consegui trazer de volta. Abra a Lixeira e tente por lá."
        self.recado.set_text(self.aviso)
        self.ler(True)

    def na_pasta(self, caminho):
        """Abre a pasta já com o arquivo marcado."""
        arquivo = Gio.File.new_for_path(caminho)
        try:
            Gio.bus_get_sync(Gio.BusType.SESSION, None).call_sync(
                "org.freedesktop.FileManager1", "/org/freedesktop/FileManager1", "org.freedesktop.FileManager1", "ShowItems",
                GLib.Variant("(ass)", ([arquivo.get_uri()], "")), None, Gio.DBusCallFlags.NONE, 8000, None)
        except GLib.Error:
            self.lancar(arquivo.get_parent().get_uri())

    def tecla(self, _, evento):
        if evento.keyval == Gdk.KEY_Escape:
            self.destroy()
            return True
        if evento.keyval == Gdk.KEY_Down and self.campo.has_focus() and self.lista.get_row_at_index(0):
            self.lista.get_row_at_index(0).grab_focus()
            return True
        if not self.campo.has_focus() and not evento.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK | Gdk.ModifierType.SUPER_MASK) \
                and (Gdk.keyval_to_unicode(evento.keyval) > 32 or evento.keyval == Gdk.KEY_BackSpace):  # voltou de um arquivo e já saiu digitando
            self.campo.grab_focus_without_selecting()
            self.campo.set_position(-1)
        return False


class App(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="br.kit.Procurar", flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.janela = None

    def do_command_line(self, chamada):
        pedido = urllib.parse.unquote(" ".join(chamada.get_arguments()[1:]))
        if not self.janela:
            self.janela = Janela(self)
            self.janela.connect("destroy", lambda *_: setattr(self, "janela", None))
            self.janela.ler()
        self.janela.campo.set_text(pedido)
        self.janela.campo.set_position(-1)
        self.janela.mostrar()
        self.janela.campo.grab_focus_without_selecting()
        self.janela.present_with_time(Gtk.get_current_event_time())
        return 0


def provar():
    aplicativo = App()
    aplicativo.set_flags(Gio.ApplicationFlags.NON_UNIQUE | Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
    aplicativo.register(None)
    janela = Janela(aplicativo)
    janela.todos = [(simples(nome), CASA + "/" + nome, False) for nome in ("Água.pdf", "Outro.txt")]
    janela.campo.set_text("agua")
    janela.mostrar()
    return 0 if len(janela.lista.get_children()) == 1 else 1


if __name__ == "__main__":
    if "--provar" in sys.argv:
        sys.exit(provar())
    GLib.set_prgname("kit-procurar")  # o nome do atalho, para a dock mostrar o ícone certo
    Gdk.set_program_class("kit-procurar")
    sys.exit(App().run(sys.argv))
