#!/usr/bin/env python3
"""Configurações: tudo o que dá para mudar no notebook numa janela só, no jeito do Windows (GTK 3).

  configuracoes.py [PÁGINA]    abre na página (ou traz para a frente, se já estiver aberta)
  configuracoes.py --provar    monta todas as páginas sem mostrar nada; o atualizador usa antes de trocar de versão

Abre quando é chamada e sai da memória ao fechar. Não usa root: o que precisa de senha abre a janela de senha do Mint.
Cada ajuste é uma Linha, e a busca mostra as mesmas linhas, já com o controle. Ajuste novo entra na função da página dele.
As cores, as fotos e o que a central também usa moram no central-rapida.py (aqui, nucleo).
"""
import atexit
import base64
import ctypes
import dataclasses
import functools
import glob
import importlib.util
import json
import math
import os
import re
import shutil
import signal
import sys
import unicodedata

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GioUnix", "2.0")
from gi.repository import Gdk, GdkPixbuf, Gio, GioUnix, GLib, Gtk, Pango  # noqa: E402

ID = "br.kit.Configuracoes"
AQUI = os.path.dirname(os.path.abspath(__file__))
guia = importlib.util.spec_from_file_location("nucleo", AQUI + "/central-rapida.py")
nucleo = importlib.util.module_from_spec(guia)
guia.loader.exec_module(nucleo)
if not hasattr(nucleo, "area_livre"):  # ela voltou para a versão 5, que não tem esta janela: abre a do Xfce, como era lá
    os.execvp("xfce4-settings-manager", ["xfce4-settings-manager"])

INICIO = os.path.expanduser("~/.config/autostart")
APAGAR = INICIO + "/kit-apagar-tela.desktop"  # o tempo de apagar a tela não fica guardado de uma sessão para outra
SONS = ("/usr/share/sounds/LinuxMint/stereo/dialog-information.ogg", "/usr/share/sounds/freedesktop/stereo/complete.oga")
VERTICAL = Gtk.Orientation.VERTICAL
TONS = nucleo.paleta(nucleo.COR_PADRAO)  # os da cor escolhida entram no App.usar_paleta

DESENHOS = {
    "rede": "M3 9C8 4 16 4 21 9M6.5 13C10 10 14 10 17.5 13M12 18H12.01",
    "rede-media": "M3 9C8 4 16 4 21 9|M6.5 13C10 10 14 10 17.5 13M12 18H12.01",  # antes do | fica quase apagado
    "rede-fraca": "M3 9C8 4 16 4 21 9M6.5 13C10 10 14 10 17.5 13|M12 18H12.01",
    "tela": "M4 5H20V16H4ZM9 20H15M12 16V20",
    "som": "M4 10V14H8L13 18V6L8 10ZM16.5 9.5C18 11 18 13 16.5 14.5M19 7C22 10 22 14 19 17",
    "mudo": "M4 10V14H8L13 18V6L8 10ZM17 10L21 14M21 10L17 14",
    "cores": "M12 3A9 9 0 1 0 12 21C14 21 13.5 19 13 18C12.5 16.5 13.5 15.5 15 15.5H18C20 15.5 21 14 21 12A9 9 0 0 0 12 3Z"
             "M8 11H8.01M11 7.5H11.01M15.5 8.5H15.51",
    "pincel": "M13 6L18 11M15.5 8.5L18 6A2.1 2.1 0 0 0 15 3L12.5 5.5M14 7L5 16L4 20L8 19L17 10",
    "programas": "M4 4H10V10H4ZM14 4H20V10H14ZM4 14H10V20H4ZM14 14H20V20H14Z",
    "pasta": "M3 6H9L11 8H21V19H3Z",
    "teclado": "M3 6H21V18H3ZM7 10H7.01M11 10H11.01M15 10H15.01M8 14H16",
    "conta": "M12 12A4 4 0 1 0 12 4A4 4 0 0 0 12 12ZM4.5 20C5.5 16 8.5 14.5 12 14.5C15.5 14.5 18.5 16 19.5 20",
    "pessoas": "M9 11A3.5 3.5 0 1 0 9 4A3.5 3.5 0 0 0 9 11ZM3 19C3.8 15.6 6 14 9 14C12 14 14.2 15.6 15 19M15.5 4.5A3.3 3.3 0 0 1 15.5 10.6"
               "M17.5 14.4C19.5 15 20.6 16.7 21 19",
    "seguranca": "M12 3L20 6V12C20 16.5 16.5 19.5 12 21C7.5 19.5 4 16.5 4 12V6ZM8.5 12L11 14.5L15.5 9.5",
    "atualizar": "M20 11A8 8 0 0 0 6 6.5L4 8.5M4 4V8.5H8.5M4 13A8 8 0 0 0 18 17.5L20 15.5M20 20V15.5H15.5",
    "letra": "M4 19L9 6L14 19M5.8 15H12.2M15 19L18 11L21 19M16 16.5H20",
    "noite": "M20 14A8 8 0 1 1 10 4A7 7 0 0 0 20 14Z",
    "sol": "M12 8A4 4 0 1 0 12 16A4 4 0 0 0 12 8ZM12 2V4M12 20V22M2 12H4M20 12H22M5 5L6.4 6.4M17.6 17.6L19 19M5 19L6.4 17.6M17.6 6.4L19 5",
    "relogio": "M12 3A9 9 0 1 0 12 21A9 9 0 0 0 12 3ZM12 7V12L15.5 14",
    "cabo": "M3 5H14V13H3ZM6 17H11M17 9H21V19H12",
    "tampa": "M5 5H19V15H5ZM2 19H22M9 19H15",
    "foto": "M4 5H20V19H4ZM4 16L9 11L13 15L16 12L20 16M15.5 9H15.51",
    "cadeado": "M6 11H18V20H6ZM8.5 11V8A3.5 3.5 0 0 1 15.5 8V11",
    "ligar": "M12 3V12M7 6.5A8 8 0 1 0 17 6.5",
    "barra": "M3 5H21V19H3ZM3 15H21M9 17H15",
    "tamanho": "M4 14H10V20H4ZM14 4H20V10H14ZM10 14L14 10",
    "sumir": "M3 5H21V19H3ZM12 8V15M9 12L12 15L15 12",
    "busca": "M10.5 4A6.5 6.5 0 1 0 10.5 17A6.5 6.5 0 0 0 10.5 4ZM15.5 15.5L20 20",
    "chave": "M15 4A5 5 0 1 0 15 14A5 5 0 0 0 15 4ZM11.5 12.5L4 20M7 17L9.5 19.5",
    "bluetooth": "M7 7.5L17 16.5L12 21V3L17 7.5L7 16.5",
    "microfone": "M12 3A3 3 0 0 0 9 6V11A3 3 0 0 0 15 11V6A3 3 0 0 0 12 3ZM5.5 11A6.5 6.5 0 0 0 18.5 11M12 17.5V21M8.5 21H15.5",
    "nota": "M9 18V5L19 3V16M9 18A2.5 2.5 0 1 1 4 18A2.5 2.5 0 0 1 9 18ZM19 16A2.5 2.5 0 1 1 14 16A2.5 2.5 0 0 1 19 16Z",
    "loja": "M5 8H19L20 20H4ZM9 11V7A3 3 0 0 1 15 7V11",
    "impressora": "M7 9V4H17V9M5 9H19V17H16M8 17H5V9M8 14H16V20H8Z",
    "estudo": "M3 5H10L12 7L14 5H21V19H14L12 21L10 19H3ZM12 7V21",
    "raio": "M13 3L5 14H11L10 21L19 10H13Z",
    "mais": "M4 7H13M17 7H20M4 17H7M11 17H20M15 4.5V9.5M9 14.5V19.5",
    "mouse": "M12 3A5.5 5.5 0 0 0 6.5 8.5V15.5A5.5 5.5 0 0 0 17.5 15.5V8.5A5.5 5.5 0 0 0 12 3ZM12 7V10",
    "toque": "M4 5H20V19H4ZM4 14.5H20M12 14.5V19",
    "rolar": "M8 4V20M4.5 7.5L8 4L11.5 7.5M16 20V4M12.5 16.5L16 20L19.5 16.5",
    "numero": "M6 7L9 5V19M14 8.5A3 3 0 1 1 19 10.5C19 13 14 15 14 19H20",
    "seta": "M5 3L19 11L12.5 12.5L9.5 19Z",
    "calendario": "M4 6H20V20H4ZM4 10H20M8 3V7M16 3V7",
    "idioma": "M12 3A9 9 0 1 0 12 21A9 9 0 0 0 12 3ZM3 12H21M12 3C8 8 8 16 12 21C16 16 16 8 12 3Z",
    "celular": "M8 3H16A1.5 1.5 0 0 1 17.5 4.5V19.5A1.5 1.5 0 0 1 16 21H8A1.5 1.5 0 0 1 6.5 19.5V4.5A1.5 1.5 0 0 1 8 3ZM11 18H13",
    "memoria": "M3 8H21V16H3ZM7 16V19M12 16V19M17 16V19M8 11.5V12.5M12 11.5V12.5M16 11.5V12.5",
    "hd": "M5 3H19V21H5ZM12 6.5A4 4 0 1 0 12 14.5A4 4 0 0 0 12 6.5ZM12 10.5H12.01M8.5 18H15.5",
    "sobre": "M12 3A9 9 0 1 0 12 21A9 9 0 0 0 12 3ZM12 11V16.5M12 7.5V7.6",
    "parar": "M8 3H16L21 8V16L16 21H8L3 16V8ZM9.5 9.5L14.5 14.5M14.5 9.5L9.5 14.5",
    "vai": "M9 5L16 12L9 19",
}

CSS = """
@define-color placeholder_text_color mix({texto2}, {controle}, .12);
window.ajustes, window.ajustes > decoration { background-color: {barra}; }
window.ajustes { color: {texto}; }
.ajustes label { color: {texto}; text-shadow: none; }
.ajustes viewport, .ajustes scrolledwindow, .ajustes stack { background-color: transparent; border: none; }
.ajustes .lado { background-color: {barra}; padding: 14px 10px 14px 14px; }
.ajustes .lado.so-desenhos { padding: 14px 8px; }
.ajustes .busca-no-alto { padding: 14px 28px 0 28px; }
.ajustes .folha { background-color: {ceu}; border-top-left-radius: 16px; }
.ajustes .cima { padding: 22px 28px 14px 22px; }
.ajustes .linhas { padding: 0 28px 24px 28px; }
.ajustes button { background-image: none; background-color: transparent; border: none; box-shadow: none; text-shadow: none; min-height: 0; min-width: 0; padding: 0;
  outline-color: {claro}; outline-style: solid; outline-width: 2px; outline-offset: -2px; -gtk-outline-radius: 10px; }
.ajustes button:disabled { opacity: .45; }
.ajustes button.item { border-radius: 10px; padding: 0 12px; min-height: 40px; }
.ajustes button.item:hover { background-color: {passou}; }
.ajustes button.item.aqui { background-color: {bloco}; }
.ajustes button.item.aqui label { font-weight: 600; }
.ajustes button.item .novidade { color: {claro}; font-size: 11px; }
.ajustes button.quem { border-radius: 12px; padding: 5px 8px; -gtk-outline-radius: 12px; }
.ajustes button.quem:hover { background-color: {passou}; }
.ajustes .nome { font-weight: 600; font-size: 14px; }
.ajustes .dica { font-size: 12px; color: {texto2}; }
.ajustes .titulo { font-weight: 700; font-size: 25px; }
.ajustes button.antes { border-radius: 9px; padding: 0 6px; }
.ajustes button.antes label { font-weight: 700; font-size: 25px; color: {texto2}; }
.ajustes button.antes:hover label { color: {texto}; }
.ajustes .cartao, .ajustes button.linha { background-color: {controle}; border: 1px solid {bloco}; border-radius: 12px; padding: 0 16px; min-height: 54px; }
.ajustes button.linha:hover { background-color: {passou}; }
.ajustes button.linha { -gtk-outline-radius: 12px; }
.ajustes .volta { background-color: {bloco2}; border: 1px solid {trilho}; border-radius: 13px; padding: 7px 7px 7px 16px; }
.ajustes .volta button.acao { background-color: {bloco}; }
.ajustes .recado { background-color: {bloco}; border-radius: 12px; padding: 10px 16px; }
.ajustes entry { background-image: none; background-color: {controle}; border: 1px solid {borda}; border-radius: 10px; color: {texto}; box-shadow: none;
  min-height: 38px; padding: 0 10px; caret-color: {texto}; }
.ajustes entry:focus { border-color: {claro}; }
.ajustes entry image { color: {texto2}; }
.ajustes entry selection { background-color: {destaque}; color: #ffffff; }
.ajustes button.acao, .ajustes button.opcao { background-color: {bloco2}; border-radius: 9px; padding: 0 14px; min-height: 34px; }
.ajustes button.opcao { background-color: {bloco}; border: 2px solid transparent; padding: 0 12px; min-height: 30px; }
.ajustes button.acao label, .ajustes button.opcao label { font-size: 13px; }
.ajustes button.acao:hover, .ajustes button.opcao:hover { background-color: {borda}; }
.ajustes button.opcao:checked, .ajustes button.acao.principal { background-color: {destaque}; }
.ajustes button.opcao:checked:hover, .ajustes button.acao.principal:hover { background-color: {destaque2}; }
.ajustes button.opcao:checked label, .ajustes button.acao.principal label { color: #ffffff; }
.ajustes button.opcao:checked, .ajustes button.acao.principal { outline-color: {texto}; }
.ajustes button.opcao:checked { border-color: {claro}; }
.ajustes button.lugar { background-color: {bloco}; border: 2px solid {bloco}; border-radius: 12px; padding: 10px 6px 8px 6px;
  outline-color: {texto}; outline-offset: 1px; -gtk-outline-radius: 14px; }
.ajustes button.lugar label { font-size: 12px; }
.ajustes button.lugar:hover { background-color: {borda}; }
.ajustes button.lugar:checked { background-color: {bloco2}; border-color: {claro}; }
.ajustes check { background-image: none; background-color: transparent; border: 1px solid {texto2}; border-radius: 5px; box-shadow: none; color: {texto};
  min-width: 16px; min-height: 16px; margin-right: 7px; }
.ajustes checkbutton { outline-color: {claro}; outline-style: solid; outline-width: 2px; outline-offset: 2px; -gtk-outline-radius: 8px; }
.ajustes check:checked { background-color: {destaque}; border-color: {destaque}; color: #ffffff; }
.ajustes switch { background-image: none; background-color: transparent; border: 2px solid {texto2}; border-radius: 13px; min-width: 44px; min-height: 22px; font-size: 1px;
  color: transparent; box-shadow: none; outline-color: {texto}; outline-style: solid; outline-width: 2px; outline-offset: 1px; -gtk-outline-radius: 14px; }
.ajustes switch:checked { background-color: {claro}; border-color: {claro}; }
.ajustes switch:disabled { opacity: .45; }
.ajustes switch slider { background-image: none; background-color: {texto2}; border: none; border-radius: 8px; min-width: 16px; min-height: 16px; margin: 3px; box-shadow: none; }
.ajustes switch image { color: transparent; -gtk-icon-source: none; }
.ajustes switch:checked slider { background-color: {barra}; }
.ajustes scale { padding: 6px 2px; }
.ajustes scale:disabled { opacity: .45; }
.ajustes scale trough { background-image: none; background-color: {trilho}; border: none; border-radius: 4px; min-height: 6px; box-shadow: none;
  outline-color: {texto}; outline-style: solid; outline-width: 2px; outline-offset: 7px; -gtk-outline-radius: 8px; }
.ajustes scale value { color: {texto2}; font-size: 12px; margin-left: 10px; }
.ajustes scale highlight { background-image: none; background-color: {claro}; border: none; border-radius: 4px; }
.ajustes scale slider { background-image: none; background-color: {claro}; border: none; box-shadow: none; min-width: 16px; min-height: 16px; margin: -5px; border-radius: 9px; }
.ajustes button.cor { border-radius: 10px; min-width: 24px; min-height: 24px; border: 3px solid transparent; background-clip: border-box;
  outline-color: {texto}; outline-offset: 1px; -gtk-outline-radius: 12px; }
.ajustes button.cor:checked { border-color: {texto}; }
.ajustes .tecla { background-color: {bloco2}; border-radius: 7px; padding: 5px 10px; font-size: 12px; font-weight: 600; }
.ajustes scrollbar { background-color: transparent; border: none; }
.ajustes scrollbar slider { background-color: {trilho}; border: none; border-radius: 4px; min-width: 6px; min-height: 40px; }
.ajustes spinner { color: {claro}; }
/* a página de Atualizações é a mesma da central */
.ajustes .de-la .controles { background-color: {controle}; border: 1px solid {bloco}; border-radius: 12px; padding: 14px 16px; }
.ajustes .de-la .controles .titulo { font-size: 16px; font-weight: 600; }
.ajustes .de-la button.energia { background-color: {bloco2}; border-radius: 9px; padding: 0 16px; min-height: 36px; }
.ajustes .de-la button.energia label { font-size: 13px; }
.ajustes .de-la button.energia:hover { background-color: {borda}; }
.ajustes .de-la button.principal { background-color: {destaque}; }
.ajustes .de-la button.principal label { color: #ffffff; }
.ajustes .de-la button.principal:hover { background-color: {destaque2}; }
"""


# ---------- peças ----------
def classe(peca, *nomes):
    for nome in nomes:
        peca.get_style_context().add_class(nome)
    return peca


@functools.lru_cache(maxsize=24)
def pintura(svg):
    return nucleo.pintura(svg)


def de_svg(svg):
    return Gtk.Image.new_from_pixbuf(pintura(svg))


def desenho(nome, lado=20, cor="texto"):
    """Pinta todos de uma vez, lado a lado, e recorta: um por um, abrir a janela demorava mais."""
    todos = "".join('<g transform="translate(%d 0)"><path d="%s" stroke-opacity=".3"/><path d="%s"/></g>' % (24 * n, apagado, traco)
                    for n, (apagado, _, traco) in enumerate(d.rpartition("|") for d in DESENHOS.values()))
    folha = pintura('<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d 24"><g fill="none" stroke="%s" stroke-width="1.8" '
                    'stroke-linecap="round" stroke-linejoin="round">%s</g></svg>' % (lado * len(DESENHOS), lado, 24 * len(DESENHOS), TONS[cor], todos))
    return Gtk.Image.new_from_pixbuf(folha.new_subpixbuf(lado * list(DESENHOS).index(nome), 0, lado, lado))


def rotulo(texto, *nomes, quebra=False):
    peca = Gtk.Label(label=texto, xalign=0)
    if quebra:  # ocupa a largura que tiver e passa para a linha de baixo se precisar
        peca.set_line_wrap(True)
        peca.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        peca.set_max_width_chars(1)
        peca.set_hexpand(True)
    else:
        peca.set_ellipsize(Pango.EllipsizeMode.END)
    return classe(peca, *nomes)


def caixa_em_pe(espaco=9):
    return Gtk.Box(orientation=VERTICAL, spacing=espaco)


def esvaziar(caixa):
    for peca in caixa.get_children():
        peca.destroy()


def se_viva(peca, funcao):
    """A resposta de um comando pode chegar depois de a pessoa trocar de página: aí não há mais o que mostrar."""
    viva = {"sim": True}
    peca.connect("destroy", lambda *_: viva.update(sim=False))
    return lambda *dados: funcao(*dados) if viva["sim"] else None


def interruptor(mudar, ligado=None):
    """Liga e desliga. ligado=None: ainda não sabe, e fica apagado até alguém chamar peca.mostrar(sim ou não)."""
    peca = Gtk.Switch(valign=Gtk.Align.CENTER)
    calado = {"sim": False}

    def mostrar(sim):
        calado["sim"] = True
        peca.set_sensitive(sim is not None)
        peca.set_active(bool(sim))
        calado["sim"] = False

    peca.mostrar = mostrar
    peca.connect("notify::active", lambda *_: calado["sim"] or mudar(peca.get_active()))
    mostrar(ligado)
    return peca


def barrinha(minimo, maximo, passo, mudar, valor=None, parar=False):
    """Arrasta de um lado para o outro. mudar(valor) espera um instante, para não rodar um comando a cada pontinho;
    com parar=True, só quando a pessoa para de arrastar."""
    peca = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, minimo, maximo, passo)
    peca.set_draw_value(False)
    peca.set_value_pos(Gtk.PositionType.RIGHT)
    peca.connect("format-value", lambda _, agora: "%d%%" % agora)
    peca.set_size_request(250, -1)
    peca.set_valign(Gtk.Align.CENTER)
    estado = {"calado": False, "espera": 0, "mexeu": 0}

    def mostrar(novo):
        estado["calado"] = True
        peca.set_sensitive(novo is not None)
        peca.set_draw_value(maximo == 100 and novo is not None)  # volume e brilho dizem o número
        peca.set_value(minimo if novo is None else novo)
        estado["calado"] = False

    def acompanhar(novo):
        """Mudou por fora, nas teclas do teclado por exemplo. Se é ela que está arrastando, quem manda é ela."""
        if GLib.get_monotonic_time() - estado["mexeu"] > 1500000:
            mostrar(novo)

    def agora():
        estado["espera"] = 0
        mudar(round(peca.get_value() / passo) * passo)
        return False

    def mexeu(_):
        if estado["calado"]:
            return
        estado["mexeu"] = GLib.get_monotonic_time()
        if estado["espera"] and not parar:
            return
        if estado["espera"]:
            GLib.source_remove(estado["espera"])
        estado["espera"] = GLib.timeout_add(700 if parar else 80, agora)

    def saiu(_):
        if estado["espera"]:  # trocou de página antes de aplicar: vale o último lugar em que a pessoa deixou
            GLib.source_remove(estado["espera"])
            agora()

    def rolou(peca, _):
        """A roda do mouse é para descer a página, não para mudar o brilho sem querer."""
        peca.stop_emission_by_name("scroll-event")
        return False

    peca.mostrar, peca.acompanhar = mostrar, acompanhar
    mostrar(valor)
    peca.connect("value-changed", mexeu)
    peca.connect("unrealize", saiu)
    peca.connect("scroll-event", rolou)
    return peca


def escolha(opcoes, atual, mudar, tipo="opcao"):
    """Botões em que só um fica marcado. opcoes: (nome, valor). Valor que não está na lista deixa todos apagados.
    tipo cor: bolinhas pintadas, e com o nome escrito a que tem valor None."""
    caixa = Gtk.Box(spacing=5 if tipo == "cor" else 6, valign=Gtk.Align.CENTER)
    nenhum, botoes = Gtk.RadioButton(), {}
    calado = {"sim": False}
    for nome, valor in opcoes:
        botao = Gtk.RadioButton.new_from_widget(nenhum)
        botao.set_mode(False)
        botao.connect("toggled", lambda b, v=valor: b.get_active() and not calado["sim"] and mudar(v))
        bolinha = tipo == "cor" and valor
        if bolinha:
            tinta = Gtk.CssProvider()
            tinta.load_from_data(("button { background-color: %s; }" % valor[0]).encode())
            botao.get_style_context().add_provider(tinta, Gtk.STYLE_PROVIDER_PRIORITY_USER + 2)
            botao.set_tooltip_text(nome)
            botao.set_valign(Gtk.Align.CENTER)
            botao.get_accessible().set_name(nome)
        else:
            botao.add(nome if isinstance(nome, Gtk.Widget) else Gtk.Label(label=nome))
        botoes[valor] = classe(botao, "opcao" if tipo == "cor" and not bolinha else tipo)
        caixa.pack_start(botao, False, False, 0)

    def mostrar(valor):
        calado["sim"] = True
        botoes.get(valor, nenhum).set_active(True)
        calado["sim"] = False

    caixa.mostrar, caixa.nenhum = mostrar, nenhum
    mostrar(atual)
    return caixa


def acoes(*botoes):
    """botoes: (nome, função). Nome vazio não aparece."""
    caixa = Gtk.Box(spacing=6, valign=Gtk.Align.CENTER)
    for nome, funcao in botoes:
        if nome:
            botao = classe(Gtk.Button(label=nome), "acao")
            botao.connect("clicked", lambda _, f=funcao: f())
            caixa.pack_start(botao, False, False, 0)
    return caixa


# ---------- ajustes do Xfce, direto pelo D-Bus ----------
def xfce(metodo, tipos, *dados):
    return Gio.bus_get_sync(Gio.BusType.SESSION, None).call_sync(
        "org.xfce.Xfconf", "/org/xfce/Xfconf", "org.xfce.Xfconf", metodo, GLib.Variant("(%s)" % tipos, dados), None,
        Gio.DBusCallFlags.NONE, 4000, None).unpack()


def ler(canal, chave, padrao=None):
    try:
        return xfce("GetProperty", "ss", canal, chave)[0]
    except GLib.Error:  # a pessoa nunca mexeu nisto: vale o de fábrica
        return padrao


def por(canal, chave, tipo, valor):
    xfce("SetProperty", "ssv", canal, chave, GLib.Variant(tipo, valor))


ENERGIA = "xfce4-power-manager"


def programa(*nomes):
    """O primeiro destes programas que existir no computador, pelo nome do atalho dele."""
    for nome in nomes:
        try:
            return GioUnix.DesktopAppInfo.new(nome + ".desktop")
        except TypeError:  # não está instalado
            continue
    return None


def lancar(app):
    try:
        app.launch(None, Gdk.Display.get_default().get_app_launch_context())
    except GLib.Error:
        pass


@dataclasses.dataclass
class Linha:
    icone: str
    nome: str
    dica: str = ""
    palavras: str = ""         # outras palavras que acham esta linha na busca. Repetir uma do nome põe a linha na frente das outras
    controle: object = None    # faz o controle da direita: recebe (janela, diz); diz(texto) troca a dica
    abre: object = None        # com isto a linha inteira vira um botão; recebe a janela
    aqui: bool = True          # este computador tem isto?
    imagem: object = None      # ícone já pronto, no lugar do desenho


@dataclasses.dataclass
class Pagina:
    linhas: object             # recebe a janela e devolve as Linha
    icone: str = None          # None: não aparece na lista da esquerda, chega-se nela por outra
    antes: str = None          # a página de onde se chega
    cima: object = None        # recebe a janela e devolve a peça especial que vem antes das linhas
    palavras: str = ""         # com isto a busca também acha a página inteira


def abre_programa(icone, nome, dica, palavras, *atalhos):
    app = programa(*atalhos)
    return Linha(icone, nome, dica, palavras, abre=lambda _: lancar(app), aqui=bool(app))


# ---------- rede e internet ----------
REDE = "org.freedesktop.NetworkManager"  # o programa do sistema que cuida da internet


def sem_barra(texto):
    """O nmcli escreve \\: e \\\\ quando o nome da rede tem dois-pontos ou barra."""
    return re.sub(r"\\(.)", r"\1", texto)


def ler_rede(depois):
    """depois(estado, nome da rede). estado: ligada, desligada, sem-conexao, conectando ou None se não há Wi-Fi."""
    def leu(certo, texto):
        for linha in texto.splitlines():
            tipo, estado, nome = (re.split(r"(?<!\\):", linha, maxsplit=2) + ["", ""])[:3]
            if certo and tipo == "wifi":
                depois("desligada" if estado == "unavailable" else "ligada" if estado.startswith("connected") else
                       "conectando" if estado.startswith("connecting") else "sem-conexao", sem_barra(nome))
                return
        depois(None, "")

    nucleo.rodar(["nmcli", "-t", "-f", "TYPE,STATE,CONNECTION", "device"], leu)


def ao_mudar_rede(peca, funcao):
    """Chama a função quando o Wi-Fi entra, cai ou troca, enquanto a peça existir. Entrar leva uns segundos e passa por uns
    oito passos: sem isto a linha ficaria parada em "Conectando..."."""
    espera = {"marca": 0}

    def agora():
        espera["marca"] = 0
        funcao()
        return False

    try:
        sistema = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
    except GLib.Error:
        return
    marca = sistema.signal_subscribe(REDE, REDE + ".Device", "StateChanged", None, None, Gio.DBusSignalFlags.NONE,
                                     lambda *_: espera["marca"] or espera.update(marca=GLib.timeout_add(400, agora)))
    peca.connect("destroy", lambda *_: sistema.signal_unsubscribe(marca))


def controle_wifi(janela, diz):
    ligando = {"ate": 0}

    def mudar(ligar):
        ligando["ate"] = GLib.get_monotonic_time() + 6000000 if ligar else 0
        diz("Ligando..." if ligar else "Desligando...")
        nucleo.rodar(["nmcli", "radio", "wifi", "on" if ligar else "off"],
                     lambda *_: GLib.timeout_add(6500 if ligar else 800, lambda: peca.atualizar() and False))

    peca = interruptor(mudar)

    def leu(estado, nome):
        if estado == "desligada" and GLib.get_monotonic_time() < ligando["ate"]:  # logo depois de ligar, ainda responde que está desligado
            return
        peca.mostrar(None if estado is None else estado != "desligada")
        diz({None: "Não encontrei o Wi-Fi deste computador", "desligada": "Desligado", "conectando": "Conectando...",
             "ligada": "Conectado em " + nome}.get(estado, "Ligado, sem rede"))

    leu = se_viva(peca, leu)

    peca.atualizar = lambda: ler_rede(leu)
    peca.atualizar()
    ao_mudar_rede(peca, peca.atualizar)
    return peca


def controle_senha_do_wifi(janela, diz):
    botao = classe(Gtk.Button(label="Ver", valign=Gtk.Align.CENTER), "acao")
    guardada = {"texto": ""}

    def clicou(_):
        if guardada["texto"]:
            guardada["texto"] = ""
            botao.set_label("Ver")
            diz("Para passar para outra pessoa")
            return
        ler_rede(se_viva(botao, perguntou))

    def perguntou(estado, nome):
        if estado != "ligada":
            diz("Não está em nenhum Wi-Fi agora")
            return
        nucleo.rodar(["nmcli", "-s", "-g", "802-11-wireless-security.psk", "connection", "show", "id", nome], se_viva(botao, leu))

    def leu(certo, texto):
        guardada["texto"] = sem_barra(texto) if certo else ""
        diz("Senha: " + guardada["texto"] if guardada["texto"] else "Este Wi-Fi não tem senha guardada")
        botao.set_label("Esconder" if guardada["texto"] else "Ver")

    botao.connect("clicked", clicou)
    return botao


def pagina_rede(_):
    tem = bool(shutil.which("nmcli"))
    return [
        Linha("rede", "Wi-Fi", "Conferindo...", "wifi internet rede sem fio conectar conexão ligar desligar modo avião roteador sinal caiu", controle_wifi),
        Linha("busca", "Escolher a rede", "As que estão por perto", "wifi internet conectar entrar senha redes",
              abre=lambda j: j.ir("Redes por perto"), aqui=tem),
        Linha("chave", "Ver a senha deste Wi-Fi", "Para passar para outra pessoa", "internet rede esqueci", controle_senha_do_wifi, aqui=tem),
        Linha("bluetooth", "Bluetooth", "Fone, mouse e caixa de som sem fio", "parear celular fone",
              abre=lambda _: lancar(programa("blueman-manager")), aqui=bool(glob.glob("/sys/class/bluetooth/*") and programa("blueman-manager"))),
        Linha("celular", "Passar fotos do celular", "Ligue no cabo e, no celular, escolha Transferir arquivos", "android iphone whatsapp usb arquivo imagem vídeo telefone",
              abre=lambda _: nucleo.abrir(["thunar", "computer:///"]), aqui=bool(shutil.which("thunar"))),
        abre_programa("mais", "Redes guardadas", "Esquecer uma rede ou mudar o endereço", "wifi internet ip dns vpn avançado conexão", "nm-connection-editor"),
    ]


LISTAR = ["nmcli", "-t", "-f", "IN-USE,SIGNAL,SECURITY,DBUS-PATH,SSID", "device", "wifi", "list", "--rescan"]
AGENTE = ('<node><interface name="%s.SecretAgent"><method name="GetSecrets">%s<arg type="a{sa{sv}}" direction="out"/></method></interface></node>'
          % (REDE, "".join('<arg type="%s" direction="in"/>' % tipo for tipo in ("a{sa{sv}}", "o", "s", "as", "u"))))


def achar_redes(texto):
    """{nome: (em uso, força, trava, o endereço dela dentro do sistema)}"""
    redes = {}
    for linha in texto.splitlines():
        em_uso, forca, trava, ponto, nome = (re.split(r"(?<!\\):", linha, maxsplit=4) + [""] * 5)[:5]
        nome, nova = sem_barra(nome), (em_uso == "*", int(forca or 0), "" if trava == "--" else trava, ponto)
        if nome and nova > redes.get(nome, (False, -1)):  # a mesma rede pode aparecer duas vezes: vale a mais forte
            redes[nome] = nova
    return redes


def entrar_em_rede_nova(ponto, senha, depois):
    """Fala direto com o sistema, e não pelo nmcli: a senha não aparece na lista de programas abertos, e senha errada tem
    resposta em segundos. O que não deu certo não fica guardado. depois("sim", "senha" ou "nao")."""
    raiz, estado = "/" + REDE.replace(".", "/"), {"acabou": False, "nova": None}

    def pedir(metodo, tipos="", *dados, onde=raiz, parte=""):
        return sistema.call_sync(REDE, onde, REDE + parte, metodo, GLib.Variant("(%s)" % tipos, dados), None, Gio.DBusCallFlags.NONE, 8000, None).unpack()

    def ve(placa):
        try:
            return ponto in pedir("GetAllAccessPoints", onde=placa, parte=".Device.Wireless")[0]
        except GLib.Error:  # é a do cabo
            return False

    def perguntaram(*pedido):
        """A senha não serviu e o sistema quer outra. Sem esta resposta, ele abriria a janela de senha dele por cima desta."""
        pedido[-1].return_dbus_error(REDE + ".SecretAgent.UserCanceled", "A pergunta é feita na janela de Configurações.")

    def mudou(*sinal):
        agora, _, motivo = sinal[-1].unpack()
        if agora in (100, 120):  # entrou, ou desistiu. Motivo 7: faltou a senha certa
            acabar("sim" if agora == 100 else "senha" if motivo == 7 else "nao")

    def acabar(como):
        if estado["acabou"]:
            return False
        estado["acabou"] = True
        if como != "sim" and estado["nova"]:
            desfazeres.insert(0, lambda: pedir("Delete", onde=estado["nova"], parte=".Settings.Connection"))
        for desfazer in desfazeres:
            try:
                desfazer()
            except GLib.Error:
                pass
        depois(como)
        return False

    desfazeres = []
    try:
        sistema = Gio.bus_get_sync(Gio.BusType.SYSTEM, None)
        placa = next((p for p in pedir("GetAllDevices")[0] if ve(p)), None)
        if not placa:
            return acabar("nao")
        escuta = sistema.signal_subscribe(REDE, REDE + ".Device", "StateChanged", placa, None, Gio.DBusSignalFlags.NONE, mudou)
        agente = sistema.register_object(raiz + "/SecretAgent", Gio.DBusNodeInfo.new_for_xml(AGENTE).interfaces[0], perguntaram, None, None)
        pedir("Register", "s", ID, onde=raiz + "/AgentManager", parte=".AgentManager")
        desfazeres += [lambda: sistema.signal_unsubscribe(escuta), lambda: sistema.unregister_object(agente),
                       lambda: pedir("Unregister", onde=raiz + "/AgentManager", parte=".AgentManager")]
        dados = {"802-11-wireless-security": {"psk": GLib.Variant("s", senha)}} if senha else {}
        estado["nova"] = pedir("AddAndActivateConnection", "a{sa{sv}}oo", dados, placa, ponto)[0]
        GLib.timeout_add_seconds(60, acabar, "nao")
    except GLib.Error:
        acabar("nao")


def redes_por_perto(janela):
    """Clicar na rede conecta. Se precisar de senha, ela aparece embaixo da própria linha."""
    fora, lista = caixa_em_pe(), caixa_em_pe()
    estado = {"ocupado": False, "digitando": None, "wifi": "", "pedido": 0, "mostrado": 0, "usada": None}

    def mudou_wifi(texto):
        """Ligou, desligou ou conectou: a lista já é outra. Enquanto a pessoa escreve a senha a lista fica parada, mas a linha da
        rede em uso não pode continuar dizendo que está conectada."""
        if not texto.endswith("...") and texto != estado["wifi"]:
            de_novo = not (estado["wifi"] and texto.startswith("Conectado"))  # acabou de entrar numa rede: as de perto são as mesmas
            estado["wifi"] = texto
            if estado["digitando"] and estado["usada"]:
                linha, nome, sinal = estado["usada"]
                linha.dica.set_text(("Conectado, " if texto == "Conectado em " + nome else "Já conhecida, ") + sinal)
            procurar(de_novo)

    def procurar(de_novo):
        """de_novo: pergunta ao Wi-Fi, que leva uns segundos. Sem isso, vale a lista que o sistema já tinha."""
        estado["pedido"] += 1
        pedido = estado["pedido"]

        def conhecidas(_, texto):
            nomes = {sem_barra(re.split(r"(?<!\\):", linha)[0]) for linha in texto.splitlines()}
            nucleo.rodar(LISTAR + ["yes" if de_novo else "no"], se_viva(fora, lambda certo, achadas: mostrar(certo, achadas, nomes, de_novo, pedido)))

        nucleo.rodar(["nmcli", "-t", "-f", "NAME,TYPE", "connection", "show"], se_viva(fora, conhecidas))

    def mostrar(certo, texto, conhecidas, acabou, pedido):
        # não tira a linha de baixo de quem está escrevendo a senha, nem troca por uma resposta que chegou atrasada
        if estado["ocupado"] or estado["digitando"] or pedido < estado["mostrado"]:
            return
        estado["mostrado"] = pedido
        redes, estado["usada"] = achar_redes(texto), None
        esvaziar(lista)
        recado.set_text("Clique na rede para entrar." if redes else "Ligue o Wi-Fi para ver as redes." if estado["wifi"] == "Desligado" else
                        "Procurando..." if not acabou else "Nenhuma rede por perto." if certo else "Não consegui procurar agora.")
        for nome, (em_uso, forca, trava, _) in sorted(redes.items(), key=lambda r: (not r[1][0], -r[1][1])):
            lista.pack_start(cartao_da_rede(nome, em_uso, forca, trava, nome in conhecidas), False, False, 0)
        lista.show_all()

    def cartao_da_rede(nome, em_uso, forca, trava, conhecida):
        icone, sinal = ("rede", "sinal forte") if forca >= 60 else ("rede-media", "sinal médio") if forca >= 35 else ("rede-fraca", "sinal fraco")
        pessoal = "802.1X" in trava  # a de faculdade e empresa, em que cada um tem o próprio usuário
        dica = ("Conectado" if em_uso else "Já conhecida" if conhecida else "Com usuário e senha" if pessoal else "Com senha" if trava
                else "Aberta, qualquer um entra")
        caixa = caixa_em_pe(6)
        senha = Gtk.Box(spacing=8, no_show_all=True)

        def clicou(_):
            if estado["ocupado"]:
                return
            if pessoal and not conhecida:
                linha.dica.set_text("Entre nela pelo desenho do Wi-Fi na barra, que pergunta o usuário e a senha.")
            elif trava and not conhecida:
                abrir = not senha.get_visible()
                estado["digitando"] = nome if abrir else None
                senha.set_visible(abrir)
                if abrir:
                    campo.grab_focus()
            else:
                entrar(None)

        cadastro = ". Se nada abrir, o Firefox mostra o cadastro dela." if em_uso and not trava else ""  # escola, praça, shopping
        linha = janela.cartao(Linha(icone, nome, dica + ", " + sinal + cadastro, abre=None if em_uso else clicou))
        if em_uso:
            estado["usada"] = linha, nome, sinal
        caixa.pack_start(linha, False, False, 0)
        campo = Gtk.Entry(visibility=False, placeholder_text="Senha desta rede", input_purpose=Gtk.InputPurpose.PASSWORD)
        campo.connect("activate", lambda *_: entrar(campo.get_text()))
        ver = Gtk.CheckButton(label="Mostrar")
        ver.connect("toggled", lambda b: campo.set_visibility(b.get_active()))
        for peca, cresce in ((rotulo("Senha"), False), (campo, True), (ver, False), (acoes(("Entrar", lambda: entrar(campo.get_text()))), False)):
            peca.show_all()
            senha.pack_start(peca, cresce, cresce, 0)
        caixa.pack_start(senha, False, False, 0)

        def entrar(texto):
            if estado["ocupado"]:
                return
            if texto is not None and len(texto) < 8:
                linha.dica.set_text("A senha tem pelo menos 8 letras ou números.")
                return
            estado["ocupado"] = True
            senha.set_sensitive(False)
            linha.dica.set_text("Entrando...")
            if conhecida:
                nucleo.rodar(["nmcli", "-w", "30", "connection", "up", "id", nome], lambda certo, _: entrou("sim" if certo else "nao"))
            else:  # pergunta de novo onde ela está, porque pode ter passado um tempo desde que a lista apareceu
                nucleo.rodar(LISTAR + ["no"], lambda _, redes: entrar_em_rede_nova(achar_redes(redes).get(nome, ("",) * 4)[3], texto, entrou))

        def entrou(como):
            estado["ocupado"] = False
            senha.set_sensitive(True)
            if como == "sim":
                estado["digitando"] = None
                procurar(False)
                return
            linha.dica.set_text("A senha não entrou. Confira e tente de novo." if como == "senha" else "Não consegui entrar agora. Tente mais perto do aparelho.")
            campo.grab_focus()

        entrou = se_viva(caixa, entrou)
        return caixa

    def chave(_, diz):
        estado["chave"] = controle_wifi(janela, lambda texto: (diz(texto), mudou_wifi(texto)))
        return estado["chave"]

    recado = rotulo("Procurando...", "dica", quebra=True)
    procurar(False)
    fora.pack_start(janela.cartao(Linha("rede", "Wi-Fi", "Conferindo...", controle=chave)), False, False, 0)
    fora.pack_start(recado, False, False, 0)
    fora.pack_start(lista, False, False, 0)
    return fora


# ---------- tela ----------
def controle_brilho(janela, diz):
    aparelho, valor = nucleo.ler_brilho()
    peca = barrinha(5, 100, 5, lambda novo: nucleo.por_brilho(aparelho, novo), valor)
    marca = GLib.timeout_add(1000, lambda: peca.acompanhar(nucleo.ler_brilho()[1]) or True)  # as teclas de brilho do teclado
    peca.connect("destroy", lambda *_: GLib.source_remove(marca))
    return peca


LETRAS = (("Normal", 96), ("Grande", 110), ("Muito grande", 124))


def controle_letras(janela, diz):
    atual = ler("xsettings", "/Xft/DPI", 96)
    atual = 96 if atual <= 0 else atual

    def trocou(valor):
        janela.lembrar("Letras trocadas", {"valor": ler("xsettings", "/Xft/DPI", 96)}, lambda antes: mudar(antes["valor"]))
        mudar(valor)

    def mudar(valor):
        POSICAO.menu_das_letras(valor)
        if valor == 96:
            xfce("ResetProperty", "ssb", "xsettings", "/Xft/DPI", False)
        else:
            por("xsettings", "/Xft/DPI", "i", valor)
        GLib.timeout_add(600, lambda: janela.pintar() and False)  # o menu e a barra têm o tamanho das letras escrito no tema

    return escolha(LETRAS, atual, trocou)


def controle_noite(janela, diz):
    def mudar(ligar):
        nucleo.rodar(["xsct", nucleo.NOITE if ligar else nucleo.DIA], lambda *_: nucleo.rodar(["xsct"], leu))

    peca = interruptor(mudar)
    leu = se_viva(peca, lambda _, texto: peca.mostrar(nucleo.noite_ligada(texto)))
    nucleo.rodar(["xsct"], leu)
    return peca


def controle_apagar(janela, diz):
    """A tela apaga por dois caminhos: o do Xfce, que ele guarda, e o do próprio X, que volta ao normal quando ela sai."""
    def mudar(minutos):
        for onde in ("ac", "battery"):
            por(ENERGIA, "/%s/dpms-on-%s-sleep" % (ENERGIA, onde), "i", minutos)
            por(ENERGIA, "/%s/dpms-on-%s-off" % (ENERGIA, onde), "i", minutos + 1 if minutos else 0)
        comando = "xset s %d %d" % (minutos * 60, minutos * 60)
        nucleo.gravar(APAGAR, "[Desktop Entry]\nType=Application\nName=Tempo de apagar a tela\nNoDisplay=true\nExec=%s\n" % comando)
        nucleo.rodar(comando.split())

    return escolha((("5 min", 5), ("10 min", 10), ("30 min", 30), ("Nunca", 0)), ler(ENERGIA, "/%s/dpms-on-ac-sleep" % ENERGIA, 10), mudar)


TAMPA = "/%s/lid-action-on-" % ENERGIA
APAGAR_SO, DORMIR, BLOQUEAR = 0, 1, 3  # os números que o Xfce usa para a tampa


def bloqueio():
    """Os ajustes do light-locker, que é quem pede a senha. Sem ele instalado, não há o que mudar."""
    tem = Gio.SettingsSchemaSource.get_default().lookup("apps.light-locker", True)
    return Gio.Settings.new("apps.light-locker") if tem else None


def ler_bloqueio(chave, padrao):
    ajustes = bloqueio()
    return ajustes.get_value(chave).unpack() if ajustes else padrao


def por_bloqueio(chave, valor):
    ajustes = bloqueio()
    if ajustes:
        ajustes.set_value(chave, GLib.Variant(ajustes.get_value(chave).get_type_string(), valor))
        Gio.Settings.sync()


def tampa():
    """(o que faz, pede senha?)"""
    acao = ler(ENERGIA, TAMPA + "ac", BLOQUEAR)
    return acao, ler_bloqueio("lock-on-suspend", True) if acao == DORMIR else acao == BLOQUEAR


def por_tampa(dormir, senha):
    for onde in ("ac", "battery"):
        por(ENERGIA, TAMPA + onde, "u", DORMIR if dormir else BLOQUEAR if senha else APAGAR_SO)
    por_bloqueio("lock-on-suspend", senha)


def controle_tampa(janela, diz):
    return escolha((("Só apagar a tela", False), ("Dormir", True)), tampa()[0] == DORMIR, lambda dormir: por_tampa(dormir, tampa()[1]))


def controle_senha_da_tampa(janela, diz):
    return interruptor(lambda sim: por_tampa(tampa()[0] == DORMIR, sim), bool(tampa()[1]))


def controle_senha_da_tela(janela, diz):
    return interruptor(lambda sim: por_bloqueio("lock-after-screensaver", 5 if sim else 0), bool(ler_bloqueio("lock-after-screensaver", 5)))


def outras_telas():
    """Televisão ou monitor ligado no cabo, fora a tela do próprio notebook."""
    nomes = []
    for caminho in sorted(glob.glob("/sys/class/drm/card*-*/status")):
        saida = caminho.split("/")[-2].split("-", 1)[1]
        if not saida.startswith(("eDP", "LVDS", "DSI")):
            try:
                with open(caminho) as arq:
                    if arq.read().strip() == "connected":
                        nomes.append(saida)
            except OSError:
                pass
    return nomes


def tem_tampa():
    return bool(glob.glob("/proc/acpi/button/lid/*") or glob.glob("/sys/class/power_supply/BAT*"))


def pagina_tela(_):
    ligadas = outras_telas()
    return [
        Linha("sol", "Brilho", "Menos brilho cansa menos a vista", "claro escuro luz clarear escurecer contraste", controle_brilho, aqui=nucleo.ler_brilho()[1] is not None),
        Linha("letra", "Tamanho das letras", "Aumenta em todos os programas de uma vez", "fonte texto pequeno grande ler zoom aumentar maior", controle_letras),
        Linha("noite", "Luz noturna", "Deixa a tela mais amarelada para estudar à noite", "amarelo azul olho vista cansada", controle_noite, aqui=bool(shutil.which("xsct"))),
        Linha("relogio", "Apagar a tela sozinha", "Quando ninguém mexe no notebook", "descanso protetor tempo desligar monitor minutos energia bateria", controle_apagar),
        Linha("tampa", "Quando fechar a tampa", "Dormir gasta menos, mas demora mais para voltar", "suspender hibernar energia bateria notebook", controle_tampa, aqui=tem_tampa()),
        Linha("cabo", "Ligar numa TV ou em outra tela", "Tem uma ligada: escolha como mostrar" if ligadas else "Nenhuma ligada agora", "monitor projetor hdmi televisão segunda duplicar resolução girar virada",
              abre=lambda _: nucleo.abrir(["xfce4-display-settings", "--minimal"] if ligadas else ["xfce4-display-settings"]), aqui=bool(shutil.which("xfce4-display-settings"))),
    ]


# ---------- som ----------
_som = {"processo": None, "querem": [], "espera": 0}


def ao_mudar_som(peca, funcao):
    """Chama a função agora e sempre que o som mudar por fora: as teclas do teclado, um fone ou uma TV que entrou.
    O pactl que avisa é um só, e sai junto com o último controle de som da tela."""
    def acalmou():
        _som["espera"] = 0
        for quer in list(_som["querem"]):
            quer()
        return False

    def leu(linhas, resultado):
        try:
            linha = linhas.read_line_finish_utf8(resultado)[0]
        except GLib.Error:
            return
        if linha is None or not _som["querem"]:
            return
        if re.search(r" on (sink|sink-input|source|card|server) #", linha):
            if _som["espera"]:
                GLib.source_remove(_som["espera"])
            _som["espera"] = GLib.timeout_add(250, acalmou)
        linhas.read_line_async(GLib.PRIORITY_DEFAULT, None, leu)

    def parar():
        numero = _som["processo"] and _som["processo"].get_identifier()
        _som["processo"] = None
        if numero:  # o force_exit() do Gio só age depois, e a janela já teria fechado
            os.kill(int(numero), signal.SIGTERM)

    def saiu(*_):
        _som["querem"].remove(funcao)
        if not _som["querem"]:
            parar()

    _som["querem"].append(funcao)
    peca.connect("destroy", saiu)
    if not _som["processo"] and shutil.which("pactl"):
        lancador = Gio.SubprocessLauncher.new(Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_SILENCE)
        lancador.setenv("LC_ALL", "C.UTF-8", True)
        _som["processo"] = lancador.spawnv(["pactl", "subscribe"])
        atexit.register(parar)  # ao fechar a janela o GTK não avisa as peças de dentro de uma área que rola
        Gio.DataInputStream.new(_som["processo"].get_stdout_pipe()).read_line_async(GLib.PRIORITY_DEFAULT, None, leu)
    funcao()


def controle_volume(alvo):
    """alvo: sink (o que sai) ou source (o microfone)."""
    def controle(janela, diz):
        padrao = "@DEFAULT_%s@" % alvo.upper()
        peca = barrinha(0, 100, 5, lambda valor: nucleo.rodar(["pactl", "set-%s-volume" % alvo, padrao, "%d%%" % valor]))

        def leu(certo, texto):
            achou = re.search(r"(\d+)%", texto) if certo else None
            peca.acompanhar(min(100, int(achou.group(1))) if achou else None)
            if not achou:
                diz("Nenhum encontrado")

        ao_mudar_som(peca, lambda: nucleo.rodar(["pactl", "get-%s-volume" % alvo, padrao], se_viva(peca, leu)))
        return peca

    return controle


def controle_mudo(janela, diz):
    peca = interruptor(lambda sim: nucleo.rodar(["pactl", "set-sink-mute", "@DEFAULT_SINK@", "1" if sim else "0"]))
    leu = se_viva(peca, lambda certo, texto: peca.mostrar("yes" in texto if certo and texto else None))
    ao_mudar_som(peca, lambda: nucleo.rodar(["pactl", "get-sink-mute", "@DEFAULT_SINK@"], leu))
    return peca


def lugares_do_som(saidas, placas):
    """[(nome, comando que manda o som para lá)]: as saídas que já existem e as que só aparecem mudando o modo da placa.
    A TV no cabo HDMI costuma ser desse segundo tipo: ou o som sai no notebook, ou sai nela."""
    def nome(texto, descricao):
        texto = texto.lower()
        return "TV" if "hdmi" in texto else descricao[:22] or "Fone sem fio" if "bluez" in texto else "USB" if "usb" in texto else "Notebook"

    lugares = [(nome(s["name"], s.get("description") or ""), ("set-default-sink", s["name"])) for s in saidas]
    for placa in placas:
        modos = placa.get("profiles") or {}
        for qual, porta in (placa.get("ports") or {}).items():
            serve = [m for m in porta.get("profiles") or [] if modos.get(m, {}).get("sinks") and modos[m].get("available", True)]
            ligada = porta.get("availability") == "available" or porta.get("availability") != "not available" and porta.get("type") != "HDMI"
            novo = nome(qual + placa["name"], placa.get("properties", {}).get("device.description") or "")
            if serve and ligada and re.search(r"output|\[out\]", qual.lower()) and placa.get("active_profile") not in serve and novo not in dict(lugares):
                lugares.append((novo, ("set-card-profile", placa["name"], max(serve, key=lambda m: modos[m].get("priority", 0)))))
    return sorted(lugares, key=lambda lugar: lugar[0] != "Notebook")


def controle_saida(janela, diz):
    """Por onde sai o som. Só vira escolha quando há mais de um lugar."""
    caixa, antes = Gtk.Box(valign=Gtk.Align.CENTER), []

    def leu(certo, texto):
        partes = []
        for linha in texto.splitlines() if certo else ():
            try:
                partes.append(json.loads(linha))
            except ValueError:
                partes.append([])
        saidas, placas = (partes + [[], []])[:2]
        atual = texto.splitlines()[-1] if certo else ""
        lugares = lugares_do_som(saidas, placas)
        if antes == [lugares, atual]:
            return
        antes[:] = [lugares, atual]
        esvaziar(caixa)
        if len(lugares) < 2:
            diz("Só o som do notebook agora" if lugares else "Nenhuma encontrada")
            return
        diz("Onde você quer ouvir")
        caixa.add(escolha(lugares[:3], ("set-default-sink", atual), lambda comando: nucleo.rodar(["pactl", *comando])))
        caixa.show_all()
        janela.arrumar()

    pergunta = "pactl -f json list sinks; echo; pactl -f json list cards; echo; pactl get-default-sink"
    ao_mudar_som(caixa, lambda: nucleo.rodar(["sh", "-c", pergunta], se_viva(caixa, leu)))
    return caixa


def volume_dos_programas(janela):
    """Um cartão por programa que está tocando agora: só esses o sistema conhece. O Firefox com três vídeos é um cartão só."""
    fora, lista, recado = caixa_em_pe(), caixa_em_pe(), rotulo("", "dica", quebra=True)
    barras, tocando = {}, {}

    def cartao_do_programa(nome):
        def mudar(valor):
            for numero in tocando.get(nome, ((), 0))[0]:
                nucleo.rodar(["pactl", "set-sink-input-volume", str(numero), "%d%%" % valor])

        def controle(_, __):
            barras[nome] = barrinha(0, 100, 5, mudar)
            return barras[nome]

        return janela.cartao(Linha("som", nome, controle=controle))

    def leu(certo, texto):
        tocando.clear()
        try:
            sons = json.loads(texto) if certo else []
        except ValueError:
            sons = []
        for som in sons:
            nome = (som.get("properties") or {}).get("application.name") or "Outro programa"
            altos = [int(canal["value_percent"].strip(" %")) for canal in (som.get("volume") or {}).values()]
            numeros, alto = tocando.get(nome, ([], 0))
            tocando[nome] = numeros + [som["index"]], max(altos + [alto])
        if set(tocando) != set(barras):
            esvaziar(lista)
            barras.clear()
            for nome in sorted(tocando):
                lista.pack_start(cartao_do_programa(nome), False, False, 0)
            lista.show_all()
            janela.arrumar()
        for nome, (_, alto) in tocando.items():
            barras[nome].acompanhar(min(100, alto))
        recado.set_text("O volume do notebook continua valendo para todos." if tocando else
                        "Nenhum programa está tocando agora. Comece uma música ou um vídeo, e ele aparece aqui.")

    fora.pack_start(recado, False, False, 0)
    fora.pack_start(lista, False, False, 0)
    ao_mudar_som(fora, lambda: nucleo.rodar(["pactl", "-f", "json", "list", "sink-inputs"], se_viva(fora, leu)))
    return fora


def controle_testar(janela, diz):
    som = next((s for s in SONS if os.path.exists(s)), None)
    return acoes(("Tocar", lambda: nucleo.rodar(["paplay", som])))


def pagina_som(_):
    return [
        Linha("som", "Volume do som", "O mesmo das teclas do teclado", "som volume alto baixo aumentar diminuir áudio ouvir escutar não sai", controle_volume("sink")),
        Linha("mudo", "Sem som", "Cala tudo sem mexer no volume", "mudo silêncio calar não sai", controle_mudo),
        Linha("cabo", "Onde o som sai", "Conferindo...", "saída não fone caixa tv hdmi bluetooth alto-falante", controle_saida),
        Linha("nota", "Testar o som", "Toca um som curto", "não sai problema", controle_testar, aqui=any(map(os.path.exists, SONS))),
        Linha("microfone", "Microfone", "O volume da sua voz nas chamadas", "gravar voz aula chamada", controle_volume("source")),
        Linha("mais", "Volume de cada programa", "Um mais alto que o outro", "som áudio misturador controle mixer",
              abre=lambda j: j.ir("Volume de cada programa"), aqui=bool(shutil.which("pactl"))),
    ]


# ---------- personalização ----------
def controle_cor(parte):
    """Bolinhas de cor. parte: barra, programas ou pastas."""
    def controle(janela, diz):
        ajustes = janela.quer_cor()
        cores = [(nome, (tom, variante)) for nome, tom, variante in (nucleo.CORES if parte == "barra" else nucleo.CORES_JANELAS)]
        if parte == "barra":
            atual = next((valor for _, valor in cores if valor[0] == ajustes["cor"]), None)
            peca = escolha(cores, atual, lambda valor: janela.pintar(cor=valor[0], da_foto=False), "cor")
            peca.pack_start(acoes(("Outra", lambda: outra_cor(janela, peca))), False, False, 2)
            return peca
        atual = ajustes[parte] and next((valor for _, valor in cores if valor[1] == ajustes[parte]), "outra")
        return escolha([*cores, ("Igual à barra", None)], atual, lambda valor: janela.pintar(**{parte: valor and valor[1]}), "cor")

    return controle


def outra_cor(janela, peca):
    escolhida = nucleo.escolher_cor(janela)
    if escolhida:
        peca.mostrar(None)
        janela.pintar(cor=escolhida, da_foto=False)


def controle_cor_da_foto(janela, diz):
    def mudar(sim):
        nova = {"da_foto": sim}
        if sim:
            nova["cor"] = nucleo.cor_da_foto(nucleo.foto_de_fundo())
        janela.pintar(**nova)
        GLib.idle_add(lambda: janela.refazer() and False)  # as bolinhas de cor

    return interruptor(mudar, bool(janela.quer_cor().get("da_foto")))


def controle_janelas(janela, diz):
    return escolha((("Escuras", False), ("Claras", True)), bool(janela.quer_cor().get("claro")), lambda claro: janela.pintar(claro=claro))


def volta_do_fundo(janela, antes):
    """antes: a foto que estava no fundo ("" se eram as ondas), a cor, e se ela vinha da foto."""
    foto = antes.pop("foto")
    if foto and os.path.exists(foto):
        for chave in nucleo.fundos():
            nucleo.xfconf("-c", "xfce4-desktop", "-p", chave, "-n", "-t", "string", "-s", foto)
    quer = janela.quer_cor()
    if not foto or any(quer.get(campo) != valor for campo, valor in antes.items()):
        janela.pintar(ondas=not foto, lembrar=False, **antes)


def controle_foto(destino, titulo):
    """destino: fundo, bloqueio ou perfil."""
    def controle(janela, diz):
        def tem():
            if destino == "perfil":
                return os.path.exists(os.path.expanduser("~/.face"))
            if destino == "bloqueio":
                return bool(nucleo.ler_ajustes().get("foto_bloqueio"))
            return bool(nucleo.foto_de_fundo())

        def lembrar():
            quer = janela.quer_cor()
            janela.lembrar("Foto trocada", {"foto": nucleo.foto_de_fundo(), "cor": quer["cor"], "da_foto": bool(quer.get("da_foto"))},
                           lambda antes: volta_do_fundo(janela, antes))

        def trocar():
            escolhida = nucleo.escolher_foto(janela, titulo)
            if not escolhida:
                return
            if destino == "fundo":
                lembrar()
            if not nucleo.trocar_foto(janela, destino, escolhida):
                janela.esquecer()
                return
            if destino == "fundo" and janela.quer_cor().get("da_foto"):
                janela.pintar(lembrar=False, cor=nucleo.cor_da_foto(nucleo.foto_de_fundo()))
            janela.refazer({"bloqueio": "Pronto. A foto nova aparece quando você bloquear o notebook."}.get(destino, ""))
            janela.mostrar_volta()

        def tirar():
            if destino == "perfil":
                nucleo.tirar_perfil()
            elif destino == "bloqueio":
                nucleo.gravar(nucleo.AJUSTES, json.dumps(dict(nucleo.ler_ajustes(), foto_bloqueio=False)))
                janela.pintar(lembrar=False)
            else:
                lembrar()
                janela.pintar(ondas=True, lembrar=False, da_foto=False)
            janela.refazer()

        minha = tem() and not (destino == "fundo" and janela.voltando_ondas)
        diz("Aparece no menu e na tela de senha" if destino == "perfil" else "Uma foto sua" if minha else "Ondas da cor escolhida")
        return acoes(("Trocar" if minha else "Escolher", trocar), (("Tirar" if destino == "perfil" else "Voltar às ondas") if minha else "", tirar))

    return controle


def pagina_cores(janela):
    abertura = nucleo.carregar_extra("abertura")
    return [
        Linha("cores", "Cor", "Barra, menu e fundo mudam juntos", "azul roxo rosa vermelho laranja verde tema", controle_cor("barra")),
        Linha("sol", "Janelas", "Claras de dia, escuras para descansar a vista", "tema escuro claro modo noturno preto branco contraste", controle_janelas),
        Linha("programas", "Cor dos programas e das pastas", "Se quiser diferente da barra", "tema janela amarelo ícone", abre=lambda j: j.ir("Programas e pastas")),
        Linha("foto", "Foto de fundo", "", "foto papel de parede área de trabalho imagem", controle_foto("fundo", "Foto de fundo")),
        Linha("pincel", "Cor tirada da foto", "A barra, o menu e as janelas combinam com ela", "cor automática combinar foto papel de parede igual",
              controle_cor_da_foto, aqui=bool(nucleo.foto_de_fundo()) and not janela.voltando_ondas),
        Linha("cadeado", "Foto da tela de bloqueio", "", "foto papel de parede senha imagem", controle_foto("bloqueio", "Foto da tela de bloqueio"),
              aqui=os.access(nucleo.BLOQUEIO, os.W_OK)),
        Linha("ligar", "Tela de ligar", "Foto e frase enquanto o notebook liga", "abertura logo iniciar", abre=lambda j: j.ir("Tela de ligar"),
              aqui=bool(abertura and abertura.da())),
        Linha("barra", "Barra e dock", "Lugar na tela e tamanho dos ícones", "menu posição embaixo esquerda direita esconder relógio tarefas", abre=lambda j: j.ir("Barra e dock")),
    ]


def pagina_partes(_):
    return [
        Linha("programas", "Programas", "A cor das janelas", "cor tema", controle_cor("programas")),
        Linha("pasta", "Pastas", "A cor do desenho", "cor ícone amarelo", controle_cor("pastas")),
    ]


# ---------- barra e dock ----------
POSICAO = nucleo.carregar_extra("posicao")


def telinha(modo):
    """A tela em miniatura, com a barra e a dock no lugar em que elas vão ficar."""
    _, barra, dock = POSICAO.MODOS[modo]
    cor, furo = TONS["texto"], TONS["controle"]
    partes = ['<rect x="1" y="1" width="70" height="42" rx="5" fill="%s" fill-opacity=".12" stroke="%s" stroke-width="1.6"/>' % (cor, cor)]

    def risco(x, y, largura, altura):
        partes.append('<rect x="%g" y="%g" width="%g" height="%g" rx="%g" fill="%s"/>' % (x, y, largura, altura, min(largura, altura, 6) / 2, cor))

    def furos(x, y, passo_x, passo_y, quantos):
        for n in range(quantos):
            partes.append('<rect x="%g" y="%g" width="4" height="4" rx="1" fill="%s"/>' % (x + n * passo_x, y + n * passo_y, furo))

    if not dock:
        partes.append('<path d="M1.8 32H70.2V38A4.2 4.2 0 0 1 66 42.2H6A4.2 4.2 0 0 1 1.8 38Z" fill="%s"/>' % cor)
        furos(6, 35, 7, 0, 4)
        furos(62, 35, 0, 0, 1)
    else:
        risco(5, 5 if barra == "cima" else 36, 62, 3)
        if dock in ("cima", "baixo"):
            risco(19, 6 if dock == "cima" else 30, 34, 8)
            furos(23, 8 if dock == "cima" else 32, 7.3, 0, 4)
        else:
            risco(6 if dock == "esquerda" else 58, 12, 8, 26)
            furos(8 if dock == "esquerda" else 60, 15, 0, 5.4, 4)
    return de_svg('<svg xmlns="http://www.w3.org/2000/svg" width="72" height="44" viewBox="0 0 72 44">%s</svg>' % "".join(partes))


def lugar_da_barra(janela):
    def figura(modo):
        caixa = caixa_em_pe(6)
        caixa.pack_start(telinha(modo), False, False, 0)
        caixa.pack_start(Gtk.Label(label=POSICAO.MODOS[modo][0], wrap=True, justify=Gtk.Justification.CENTER), False, False, 0)
        return caixa

    def mudou(modo):
        antes = janela.quer_barra()["posicao"]
        janela.mudar_barra(posicao=modo)
        if "windows" in (antes, modo):  # a barra do Windows não tem as mesmas escolhas
            GLib.idle_add(refeita)

    def refeita():
        janela.refazer()  # o foco volta para a escolhida: em outra, o contorno do teclado parecia uma segunda escolha
        next(botao for botao in janela.lugares.get_children() if botao.get_active()).grab_focus()

    def clicou(botao, modo):
        """Clicar na que já está marcada arruma a barra: serve para quem tirou ou arrastou uma peça sem querer."""
        if marcada["modo"] == modo and not janela._fazendo:
            janela.mudar_barra(posicao=modo)
        marcada["modo"] = modo

    cartao = classe(caixa_em_pe(10), "cartao")
    nome = rotulo("Onde ficam os programas", "nome")
    nome.set_margin_top(12)
    cartao.pack_start(nome, False, False, 0)
    modos = escolha([(figura(modo), modo) for modo in POSICAO.MODOS], janela.quer_barra()["posicao"], mudou, "lugar")
    janela.lugares, marcada = modos, {"modo": janela.quer_barra()["posicao"]}
    modos.set_homogeneous(True)
    modos.set_margin_bottom(14)
    for botao, modo in zip(modos.get_children(), POSICAO.MODOS):
        botao.connect("clicked", clicou, modo)
        modos.set_child_packing(botao, True, True, 0, Gtk.PackType.START)
    cartao.pack_start(modos, False, False, 0)
    return cartao


def pagina_barra(janela):
    agora = janela.quer_barra()
    return [
        Linha("relogio", "Barra do relógio", "O fundo dela", "transparente cheia flutuando fundo", aqui=agora["posicao"] != "windows",
              controle=lambda j, d: escolha([(nome, valor) for valor, nome in POSICAO.ESTILOS.items()], agora["barra"], lambda v: j.mudar_barra(estilo_barra=v))),
        Linha("tamanho", "Tamanho dos ícones", "Do menor para o maior", "dock grande pequeno aumentar",
              controle=lambda j, d: barrinha(1, len(POSICAO.TAMANHOS), 1, lambda v: j.mudar_barra(tamanho=int(v)), agora["tamanho"], parar=True)),
        Linha("sumir", "Esconder sozinha", "Ela volta com o mouse no risquinho da beirada",
              "dock sumir aparecer sempre nunca tapa atrapalha",
              controle=lambda j, d: escolha((("Nunca", 0), ("Se precisar", 1), ("Sempre", 2)), agora["esconder"],
                                            lambda qual: j.mudar_barra(esconder_dock=qual, escolheu_esconder=True))),
        Linha("barra", "Arrumar a barra", "Se um pedaço dela sumiu ou saiu do lugar", "consertar voltar perdi tirou apagou menu relógio dock wi-fi som quebrou",
              controle=lambda j, d: acoes(("Arrumar", j.mudar_barra))),
    ]


# ---------- programas ----------
def controle_estudo(janela, diz):
    return interruptor(lambda sim: por("xfce4-notifyd", "/do-not-disturb", "b", sim), bool(ler("xfce4-notifyd", "/do-not-disturb", False)))


def controle_desempenho(janela, diz):
    peca = interruptor(lambda sim: nucleo.rodar(["sudo", "-n", nucleo.MODO_CPU, "maximo" if sim else "economia"]))
    try:
        with open("/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor") as arq:
            peca.mostrar(arq.read().strip() == "performance")
    except OSError:
        diz("Este computador não deixa mudar")
    return peca


def pagina_programas(_):
    return [
        abre_programa("loja", "Instalar ou tirar programas", "Os do Mint, conferidos", "baixar jogo aplicativo desinstalar remover loja", "mintinstall"),
        Linha("ligar", "Abrem sozinhos ao entrar", "Com menos programas, liga mais rápido", "iniciar inicialização automático lento", abre=lambda j: j.ir("Abrem ao entrar")),
        Linha("parar", "Fechar programa travado", "Quando algo para de responder", "travou travando não responde encerrar", abre=lambda j: j.ir("Fechar programa travado")),
        abre_programa("mais", "Programas preferidos", "Qual abre site, foto, vídeo e texto", "padrão navegador firefox word excel powerpoint pdf abrir com", "xfce4-mime-settings"),
        abre_programa("impressora", "Impressora", "Colocar uma ou ver o que está na fila", "imprimir papel tinta scanner", "system-config-printer"),
        Linha("estudo", "Modo estudo", "Nenhum aviso aparece na tela", "notificação silêncio foco não perturbe", controle_estudo),
        Linha("raio", "Desempenho máximo", "Mais rápido, e esquenta um pouco mais", "lento travando processador velocidade desempenho energia economia", controle_desempenho,
              aqui=os.path.exists(nucleo.MODO_CPU)),
        Linha("programas", "Mais ajustes do sistema", "Tudo o que veio com o Mint", "avançado painel de controle drivers firewall fontes", abre=lambda j: j.ir("Mais ajustes")),
    ]


# o que veio com o Mint e dá para desligar sem estragar nada. O resto, que o sistema precisa, não aparece na lista
JANELAS = [sys.executable, "-I", AQUI + "/ligeiro.py", AQUI + "/janelas.py"]


def programas_abertos(janela):
    """O que ela procura quando algo trava: a lista do que está aberto, com um botão que fecha. Só força depois de tentar por bem."""
    fora, lista, recado = caixa_em_pe(), caixa_em_pe(), rotulo("Conferindo...", "dica", quebra=True)
    tentou = set()

    def cartao_do_programa(numero, titulo, programa):
        travou = numero in tentou

        def fechar():
            linha.dica.set_text("Fechando...")
            linha.dica.show()
            nucleo.rodar(JANELAS + ["forcar" if travou else "fechar", str(numero)])
            tentou.add(numero)
            GLib.timeout_add(1000 if travou else 3000, conferir)

        dica = "Não fechou. Veja se ele está perguntando alguma coisa. Forçar perde o que não foi salvo." if travou else ""
        linha = Linha("programas", titulo, dica, controle=lambda *_: acoes(("Forçar" if travou else "Fechar", fechar)))
        if Gtk.IconTheme.get_default().has_icon(programa.lower()):
            linha.imagem = Gio.ThemedIcon.new(programa.lower())
        linha = janela.cartao(linha)
        return linha

    def leu(certo, texto):
        try:
            abertos = [j for j in json.loads(texto) if j["programa"].lower() != "xfce-settings-manager"] if certo else []  # menos esta
        except ValueError:
            abertos = []
        esvaziar(lista)
        for aberto in abertos:
            lista.pack_start(cartao_do_programa(aberto["janela"], aberto["titulo"], aberto["programa"]), False, False, 0)
        lista.show_all()
        janela.arrumar()
        recado.set_text("Feche o que travou. O resto continua como está." if abertos else "Nenhum programa aberto.")

    leu = se_viva(fora, leu)

    def conferir():
        nucleo.rodar(JANELAS, leu)
        return False

    fora.pack_start(recado, False, False, 0)
    fora.pack_start(lista, False, False, 0)
    conferir()
    return fora


def pagina_abertos(_):
    return [abre_programa("mais", "Ver tudo o que está rodando", "O Gerenciador de tarefas do Mint", "monitor do sistema processos", "xfce4-taskmanager")]


CONHECIDOS = {
    "blueman": ("Bluetooth", "O desenho dele perto do relógio"),
    "mintupdate": ("Aviso de atualizações do Mint", "O escudo perto do relógio"),
    "mintreport": ("Avisos do sistema", "Mostra quando algo precisa de atenção"),
    "mintreport-tray": ("Avisos do sistema", "Mostra quando algo precisa de atenção"),
    "mintwelcome": ("Boas-vindas do Mint", "A janela da primeira vez"),
    "print-applet": ("Fila da impressora", "Aparece quando algo está imprimindo"),
    "sticky": ("Notas adesivas", "Abre as suas notas ao entrar"),
    "warpinator-autostart": ("Passar arquivo entre computadores", "Warpinator"),
    "clockenstein-daemon": ("Alarmes do relógio", "Toca os alarmes que você marcou"),
    "clockenstein-notification-agent": ("Avisos dos alarmes", "Junto com os alarmes do relógio"),
}


def ao_entrar():
    """[(arquivo dela, arquivo do sistema ou None, nome, dica, ligado)] dos programas que abrem sozinhos."""
    lista = []
    nomes = {os.path.basename(c) for c in glob.glob(INICIO + "/*.desktop")} | {n + ".desktop" for n in CONHECIDOS}
    for nome in sorted(nomes):
        dela, do_sistema = INICIO + "/" + nome, "/etc/xdg/autostart/" + nome
        original = os.path.exists(do_sistema)
        if nome.startswith("kit-") or original and nome[:-8] not in CONHECIDOS or not original and not os.path.exists(dela):
            continue
        dados = GLib.KeyFile()
        try:
            dados.load_from_file(dela if os.path.exists(dela) else do_sistema, GLib.KeyFileFlags.NONE)
            titulo = dados.get_locale_string("Desktop Entry", "Name", None)
        except GLib.Error:
            continue

        def valor(chave, padrao=""):
            try:
                return dados.get_string("Desktop Entry", chave)
            except GLib.Error:
                return padrao

        if not original and not shutil.which((valor("Exec").split() or [""])[0].strip('"')):  # sobra de um programa que já saiu
            continue
        titulo, dica = CONHECIDOS.get(nome[:-8], (titulo, "Colocado por você"))
        lista.append((dela, do_sistema if original else None, titulo, dica, valor("Hidden") != "true"))
    return lista


def por_ao_entrar(dela, do_sistema, ligar):
    """Nada é apagado: o desligado fica guardado com uma marca, que é o jeito do próprio Xfce."""
    dados = GLib.KeyFile()
    dados.load_from_file(dela if os.path.exists(dela) else do_sistema, GLib.KeyFileFlags.KEEP_COMMENTS | GLib.KeyFileFlags.KEEP_TRANSLATIONS)
    dados.set_boolean("Desktop Entry", "Hidden", not ligar)
    nucleo.gravar(dela, dados.to_data()[0])


def pagina_ao_entrar(_):
    return [Linha("ligar", nome, dica, controle=lambda j, d, a=dela, s=do_sistema, sim=ligado: interruptor(lambda v: por_ao_entrar(a, s, v), sim))
            for dela, do_sistema, nome, dica, ligado in ao_entrar()]


def explica_ao_entrar(_):
    return rotulo("Vale na próxima vez que você entrar. O que o sistema precisa não aparece aqui, então pode desligar sem medo." if ao_entrar()
                  else "Nenhum programa seu abre sozinho.", "dica", quebra=True)


# já têm lugar próprio nesta janela, ou não servem fora dela
SEM_REPETIR = {"xfce-settings-manager", "br.kit.CentralRapida", "xfce-backdrop-settings", "xfce-display-settings", "xfce-mouse-settings", "xfce-ui-settings",
               "xfce4-power-manager-settings", "mintinstall", "system-config-printer", "nm-connection-editor", "blueman-manager",
               "org.pulseaudio.pavucontrol", "pavucontrol", "xfce4-mime-settings", "mintsysadm-settings-user", "mintupdate", "panel-preferences",
               "mintdrivers", "mintlocale", "mintsysadm-users", "time", "onboard", "cinnamon-settings-user"}
MAIS_PALAVRAS = {"xfce-keyboard-settings.desktop": " acento cedilha ç trocadas"}


def outros_ajustes(_):
    """Os outros programas de ajuste que vieram com o sistema, para nada ficar sem caminho."""
    achados = [app for app in Gio.AppInfo.get_all() if app.should_show() and "Settings" in (app.get_categories() or "").split(";")
               and (app.get_id() or "").removesuffix(".desktop") not in SEM_REPETIR and not app.get_id().startswith("kit-")]
    return [Linha("mais", app.get_display_name(), app.get_description() or "", " ".join(app.get_keywords()) + MAIS_PALAVRAS.get(app.get_id(), ""),
                  abre=lambda _, a=app: lancar(a), imagem=app.get_icon())
            for app in sorted(achados, key=lambda a: simples(a.get_display_name()))]


# ---------- teclado e mouse ----------
def mouses(so_toque=False):
    """Nome de cada mouse e mousepad do jeito que o Xfce guarda: "ETPS/2 Elantech Touchpad" vira ETPS2_Elantech_Touchpad."""
    lugar = Gdk.Display.get_default().get_default_seat()
    tipos = (Gdk.InputSource.TOUCHPAD,) if so_toque else (Gdk.InputSource.TOUCHPAD, Gdk.InputSource.MOUSE, Gdk.InputSource.TRACKPOINT)
    nomes = [a.get_name() for a in lugar.get_slaves(Gdk.SeatCapabilities.ALL_POINTING) if a.get_source() in tipos or "touchpad" in a.get_name().lower()]
    return [re.sub(r"[^A-Za-z0-9_-]", "", nome.replace(" ", "_")) for nome in nomes if not nome.startswith("Virtual core")]


def nos_mouses(chave, tipo, so_toque=False):
    """Muda o mesmo ajuste em todos: no notebook são o mousepad e o mouse de cabo."""
    def mudar(valor):
        for nome in mouses(so_toque):
            por("pointers", "/%s/%s" % (nome, chave), tipo, int(valor) if tipo == "i" else valor)

    return mudar


def do_mouse(chave, padrao, so_toque=False):
    return next((v for v in (ler("pointers", "/%s/%s" % (nome, chave)) for nome in mouses(so_toque)) if v is not None), padrao)


def controle_velocidade(janela, diz):
    return barrinha(0, 10, 1, nos_mouses("Acceleration", "d"), do_mouse("Acceleration", 5.0))


def controle_do_mouse(chave, tipo, padrao, so_toque=False, ao_contrario=False):
    def controle(janela, diz):
        mudar = nos_mouses(chave, tipo, so_toque)
        return interruptor(lambda sim: mudar(sim != ao_contrario), bool(do_mouse(chave, padrao, so_toque)) != ao_contrario)

    return controle


def controle_seta(janela, diz):
    atual = ler("xsettings", "/Gtk/CursorThemeSize", 24)
    return escolha((("Normal", 24), ("Grande", 36), ("Enorme", 48)), min((24, 36, 48), key=lambda lado: abs(lado - atual)),
                   lambda lado: por("xsettings", "/Gtk/CursorThemeSize", "i", lado))


def controle_numeros(janela, diz):
    """O Xfce guarda ao sair como a trava estava e repete na próxima vez, então um toque sem querer desligaria para sempre.
    Ligado aqui, ele não mexe mais nela: quem liga é a tela de senha."""
    def mudar(sim):
        por("keyboards", "/Default/RestoreNumlock", "b", not sim)
        por("keyboards", "/Default/Numlock", "b", sim)
        x11 = ctypes.CDLL("libX11.so.6")  # e já vale agora
        x11.XOpenDisplay.restype = ctypes.c_void_p
        tela = ctypes.c_void_p(x11.XOpenDisplay(None))
        trava = x11.XkbKeysymToModifiers(tela, 0xFF7F)
        x11.XkbLockModifiers(tela, 0x100, trava, trava if sim else 0)
        x11.XCloseDisplay(tela)

    return interruptor(mudar, not ler("keyboards", "/Default/RestoreNumlock", True) or bool(ler("keyboards", "/Default/Numlock", True)))


TECLAS = (("Windows", "Abre o menu"), ("Windows + A", "Abre a central rápida"), ("Windows + I", "Abre esta tela"), ("Windows + E", "Abre os arquivos"),
          ("Windows + L", "Bloqueia, com senha para voltar"), ("Windows + D", "Mostra a área de trabalho; de novo, volta tudo"),
          ("Windows + seta para o lado", "Põe a janela em metade da tela"), ("Windows + seta para cima", "Janela na tela inteira"),
          ("Print", "Copia a tela e guarda em Imagens", "captura foto"), ("Windows + Shift + S", "Copia só um pedaço da tela", "captura recorte foto"), ("Ctrl + Alt + Del", "Fecha programa travado"),
          ("Alt + rodinha do mouse", "Aumenta a tela, como uma lupa"))


def controle_tecla(qual):
    return lambda janela, diz: classe(Gtk.Label(label=qual, valign=Gtk.Align.CENTER), "tecla")


def pagina_teclas(_):
    return [Linha("teclado", o_que, "", " ".join(("atalho tecla", qual, *mais)), controle_tecla(qual)) for qual, o_que, *mais in TECLAS]


def pagina_mouse(_):
    tem, toque = bool(mouses()), bool(mouses(True))
    return [
        Linha("mouse", "Velocidade da seta", "Para a direita, mais rápida", "mouse mousepad ponteiro cursor lento rápido", controle_velocidade, aqui=tem),
        Linha("toque", "Tocar no mousepad para clicar", "Sem precisar apertar até o fundo", "touchpad clique toque",
              controle_do_mouse("Properties/libinput_Tapping_Enabled", "i", 0, True), aqui=toque),
        Linha("rolar", "Rolar como no celular", "A página acompanha os dedos", "mousepad touchpad rolagem dois dedos contrário",
              controle_do_mouse("ReverseScrolling", "b", False), aqui=tem),
        Linha("pessoas", "Mouse para canhoto", "Troca o botão da esquerda pelo da direita", "mão esquerda botões",
              controle_do_mouse("RightHanded", "b", True, ao_contrario=True), aqui=tem),
        Linha("seta", "Tamanho da seta", "Mais fácil de achar na tela", "mouse ponteiro cursor grande", controle_seta),
        Linha("numero", "Números já ligados ao entrar", "O teclado de números da direita", "num lock numlock numérico", controle_numeros),
        abre_programa("teclado", "Teclado na tela", "Para escrever com o mouse", "virtual onboard acessibilidade", "onboard"),
        Linha("teclado", "Teclas que ajudam", "Atalhos iguais aos do Windows", "atalho windows print", abre=lambda j: j.ir("Teclas que ajudam")),
    ]


# ---------- conta, segurança e atualizações ----------
def linha_da_senha():
    return Linha("chave", "Trocar a senha", "A que você digita para entrar", "senha mudar nova esqueci login usuário bloqueio", abre=lambda janela: janela.ir("Trocar a senha"),
                 aqui=bool(shutil.which("passwd")))


def trocar_senha(janela):
    """Quem confere a senha de agora e troca é o passwd, do próprio sistema. Aqui só se pergunta e se explica a resposta dele."""
    folha = classe(caixa_em_pe(4), "cartao")
    campos = []
    for nome in ("Senha de agora", "Senha nova", "Senha nova outra vez"):
        campo = Gtk.Entry(visibility=False, input_purpose=Gtk.InputPurpose.PASSWORD, width_chars=30, halign=Gtk.Align.START, margin_bottom=8)
        letras = rotulo(nome, "nome")
        letras.set_margin_top(0 if campos else 14)
        letras.set_mnemonic_widget(campo)  # o leitor de tela diz o nome do campo
        folha.pack_start(letras, False, False, 0)
        folha.pack_start(campo, False, False, 0)
        campos.append(campo)
    recado = rotulo("Use pelo menos 6 letras ou números.", "dica", quebra=True)
    folha.pack_start(recado, False, False, 0)

    def trocar():
        agora, nova, repetida = (campo.get_text() for campo in campos)
        qual, texto = ((0, "Escreva a senha que você usa hoje.") if not agora else
                       (1, "Curta demais. Use pelo menos 6 letras ou números.") if len(nova) < 6 else
                       (2, "As duas senhas novas estão diferentes. Escreva de novo.") if nova != repetida else
                       (1, "A senha nova é igual à de agora.") if nova == agora else (None, "Trocando..."))
        recado.set_text(texto)
        if qual is not None:
            campos[qual].grab_focus()
            return
        folha.set_sensitive(False)
        janela.segurar = True  # se a pessoa fechar a janela agora, a troca termina antes de sair
        nucleo.rodar(["sh", "-c", "exec passwd 2>&1"], respondeu, "\n".join((agora, nova, nova, "")))

    def respondeu(certo, texto):
        janela._soltar()
        explicar(certo, texto)

    def explicar(certo, texto):
        folha.set_sensitive(True)
        if certo:  # sem botão nenhum: um Enter a mais não abre a pergunta de novo
            esvaziar(folha)
            pronto, depois = rotulo("Pronto, a senha foi trocada", "nome", quebra=True), rotulo("Da próxima vez, entre com a senha nova.", "dica", quebra=True)
            pronto.set_margin_top(14)
            depois.set_margin_bottom(14)
            folha.pack_start(pronto, False, False, 0)
            folha.pack_start(depois, False, False, 0)
            folha.show_all()
            return
        _, aceitou, motivo = texto.partition("New password:")  # ele só pergunta a nova se a de agora estiver certa
        recado.set_text("A senha de agora não é essa. Confira e tente de novo." if not aceitou else
                        "Curta demais. Ponha mais letras ou números." if re.search("longer|shorter", motivo) else
                        "Essa é fácil de adivinhar. Escolha outra.")
        campos[1 if aceitou else 0].grab_focus()

    explicar = se_viva(folha, explicar)
    campos[0].connect("activate", lambda *_: campos[1].grab_focus())
    campos[1].connect("activate", lambda *_: campos[2].grab_focus())
    campos[2].connect("activate", lambda *_: trocar())
    ver = Gtk.CheckButton(label="Mostrar")
    ver.connect("toggled", lambda b: [campo.set_visibility(b.get_active()) for campo in campos])
    embaixo = Gtk.Box(spacing=18, margin_top=8, margin_bottom=14)
    botao = classe(Gtk.Button(label="Trocar"), "acao", "principal")
    botao.connect("clicked", lambda *_: trocar())
    embaixo.pack_start(botao, False, False, 0)
    embaixo.pack_start(ver, False, False, 0)
    folha.pack_start(embaixo, False, False, 0)
    GLib.idle_add(se_viva(folha, lambda: campos[0].grab_focus()))
    return folha


def pagina_conta(_):
    return [
        Linha("conta", "Foto de perfil", "", "foto imagem rosto usuário", controle_foto("perfil", "Foto de perfil")),
        linha_da_senha(),
        abre_programa("conta", "Seu nome", "O que aparece no menu e na tela de entrar", "usuário login conta mudar trocar", "mintsysadm-settings-user", "cinnamon-settings-user", "users"),
        abre_programa("calendario", "Data e hora", "Já se acerta sozinha pela internet", "relógio fuso horário", "time", "mintsysadm"),
        abre_programa("idioma", "Idioma", "A língua dos programas", "português inglês língua região", "mintlocale"),
        abre_programa("pessoas", "Outras pessoas neste notebook", "Cada uma com a sua senha", "usuário conta nova nome convidado", "mintsysadm-users", "users"),
    ]


SELO = {True: ("#3fbf68", "M7 12.5L10.5 16L17 8.5"), False: ("#ffc53d", "M12 6.5V13M12 17V17.1"), None: ("#9fb0cc", "M8 12H8.1M12 12H12.1M16 12H16.1")}
_pendentes = {"marca": None, "texto": ""}  # demora uns segundos: só pergunta de novo se algo foi instalado ou a lista mudou


def conferencia(janela):
    """O que o seguranca.py confere, com um botão no que dá para resolver. Confere toda vez que a página abre."""
    seguranca = nucleo.carregar_extra("seguranca")
    fora, achados, precisam, saiu = caixa_em_pe(), {}, set(), {"sim": False}

    def faixa(bom, nome, texto, lado, resolver=None):
        cor, traco = SELO[bom]
        corpo = classe(Gtk.Box(spacing=14), "cartao")
        corpo.pack_start(de_svg('<svg xmlns="http://www.w3.org/2000/svg" width="{0}" height="{0}" viewBox="0 0 24 24"><circle cx="12" cy="12" r="11" fill="{1}"/>'
                                '<path d="{2}" fill="none" stroke="#10151f" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/></svg>'
                                .format(lado, cor, traco)), False, False, 0)
        letras = Gtk.Box(orientation=VERTICAL, spacing=1, valign=Gtk.Align.CENTER, margin_top=8, margin_bottom=8)
        letras.pack_start(rotulo(nome, "nome", quebra=True), False, False, 0)
        letras.pack_start(rotulo(texto, "dica", quebra=True), False, False, 0)
        corpo.pack_start(letras, True, True, 0)
        if resolver:
            corpo.pack_end(acoes(resolver), False, False, 0)
        return corpo

    def resolver(nome, comando):
        if comando[0] not in ("pkexec", "xfconf-query"):  # abre um programa; quando a pessoa voltar para esta janela, confere de novo
            nucleo.abrir(comando)
            saiu["sim"] = True
            return
        achados[nome] = (None, "Mudando...")  # resolve aqui mesmo e confere de novo
        mostrar()
        janela.segurar = True  # a janela da senha pode demorar
        nucleo.rodar(comando, lambda *_: (vivo(), janela._soltar()))

    def mostrar():
        esvaziar(fora)
        vistos = [(nome, achados[nome]) for nome, _, _ in seguranca.ITENS if achados.get(nome)]
        avisos = sum(1 for _, achado in vistos if achado[0] is False)
        if any(achado[0] is None for _, achado in vistos):
            fora.pack_start(faixa(None, "Conferindo...", "Só um instante.", 34), False, False, 0)
        elif avisos:
            fora.pack_start(faixa(False, "1 aviso" if avisos == 1 else "%d avisos" % avisos, "Veja abaixo o que dá para fazer.", 34), False, False, 0)
        else:
            fora.pack_start(faixa(True, "Está tudo protegido", "Conferido agora.", 34), False, False, 0)
        # o que precisa dela vem primeiro, e continua no mesmo lugar depois de resolvido
        precisam.update(nome for nome, achado in vistos if achado[0] is False)
        for nome, (bom, texto, *botao) in sorted(vistos, key=lambda item: item[0] not in precisam):
            pode = botao and shutil.which(botao[1][1 if botao[1][0] == "pkexec" else 0])
            fora.pack_start(faixa(bom, nome, texto, 22, (botao[0], lambda n=nome, c=botao[1]: resolver(n, c)) if pode else None), False, False, 0)
        fora.show_all()

    def conferir():
        for nome, funcao, comando in seguranca.ITENS:
            if not comando:
                achados[nome] = funcao()
            elif seguranca.existe(comando):
                marca = [os.stat(c).st_mtime_ns for c in ("/var/lib/dpkg/status", "/var/lib/apt/lists") if os.path.exists(c)]
                if comando is seguranca.PENDENTES and _pendentes["marca"] == marca:
                    achados[nome] = funcao(_pendentes["texto"])
                    continue
                achados[nome] = (None, "Conferindo...")

                def chegou(certo, texto, nome=nome, funcao=funcao, comando=comando, marca=marca):
                    # o xfconf responde com erro quando ninguém mexeu no ajuste: é o padrão, desligado. E há computador que não examina o disco
                    if certo or comando is not seguranca.PENDENTES:
                        if comando is seguranca.PENDENTES:
                            _pendentes.update(marca=marca, texto=texto)
                        achados[nome] = funcao(texto)
                    else:
                        achados[nome] = (True, "Não deu para conferir agora.")
                    mostrar()

                nucleo.rodar(comando, se_viva(fora, chegou))
        mostrar()

    def voltou(*_):
        if saiu["sim"] and janela.is_active():
            saiu["sim"] = False
            conferir()

    vivo = se_viva(fora, conferir)
    marca = janela.connect("notify::is-active", voltou)
    fora.connect("destroy", lambda *_: janela.disconnect(marca))
    conferir()
    return fora


def topo_da_seguranca(janela):
    """A troca de senha vem antes das conferências, à vista. Na busca ela já aparece pela página Conta."""
    topo = caixa_em_pe()
    senha = linha_da_senha()
    if senha.aqui:
        topo.pack_start(janela.cartao(senha), False, False, 0)
    topo.pack_start(conferencia(janela), False, False, 0)
    return topo


def pagina_seguranca(_):
    tem = bool(bloqueio())
    return [
        Linha("cadeado", "Pedir senha ao fechar a tampa", "Ninguém mexe nas suas coisas", "bloquear bloqueio suspender dormir", controle_senha_da_tampa, aqui=tem),
        Linha("relogio", "Pedir senha quando a tela apaga", "Também quando ela apaga sozinha", "bloquear bloqueio descanso", controle_senha_da_tela, aqui=tem),
    ]


def conteudo(caminho):
    try:
        with open(caminho, encoding="utf-8", errors="replace") as arq:
            return arq.read().replace("\0", "").strip()
    except OSError:
        return ""


def tempo_de_ligar():
    """Quanto demorou até a tela de senha da última vez, e a média das vezes de antes de o kit cuidar disso."""
    ligadas = {"sim": [], "nao": []}
    for linha in conteudo("/var/lib/kit-medidas/resumo.txt").splitlines():
        achou = re.search(r" senha=(\d+)\S* .*\brapido=(sim|nao)", linha)
        if achou:
            ligadas[achou.group(2)].append(int(achou.group(1)))
    antes, agora = ligadas["nao"], ligadas["sim"] or ligadas["nao"]
    if not agora:
        return ""
    texto = "%d segundos até a tela de senha" % agora[-1]
    return texto + ". Antes eram uns %d" % (sum(antes) / len(antes)) if ligadas["sim"] and antes else texto


def pagina_sobre(_):
    def virgula(numero):
        return ("%.1f" % numero).replace(".", ",").replace(",0", "")

    modelo = " ".join(conteudo("/sys/class/dmi/id/" + nome) for nome in ("sys_vendor", "product_name")).strip()
    chip = re.search(r"model name\s*: (.*)", conteudo("/proc/cpuinfo"))
    chip = re.sub(r"\((R|TM|tm)\)|\bCPU\b|@.*|\s+(?=\s)", "", chip.group(1)).strip() if chip else ""
    memoria = {nome: int(valor) / 2 ** 20 for nome, valor in re.findall(r"(Mem\w+):\s+(\d+) kB", conteudo("/proc/meminfo"))}
    total, _, livre = shutil.disk_usage(os.path.expanduser("~"))
    sistema = re.search(r'PRETTY_NAME="(.*)"', conteudo("/etc/os-release"))
    versao = re.search(r'"numero": *(\d+)', conteudo(AQUI + "/versao.json"))
    return [linha for linha in (
        Linha("tampa", "Computador", modelo),
        Linha("raio", "Processador", chip),
        Linha("memoria", "Memória", "%d GB, com %s GB livres agora" % (math.ceil(memoria.get("MemTotal", 0)), virgula(memoria.get("MemAvailable", 0)))),
        Linha("hd", "Espaço para guardar coisas", "Sobram %s GB de %s GB" % (virgula(livre / 1e9), virgula(total / 1e9))),
        Linha("programas", "Sistema", sistema.group(1) if sistema else ""),
        Linha("cores", "Visual do notebook", "Versão " + versao.group(1) if versao else ""),
        Linha("relogio", "Da última vez, ligou em", tempo_de_ligar()),
    ) if linha.dica]


def pagina_atualizacoes(_):
    return [
        abre_programa("atualizar", "Programas e sistema", "O Gerenciador de Atualizações do Mint", "atualizar mint firefox", "mintupdate"),
        abre_programa("mais", "Peças do computador", "O Gerenciador de Drivers do Mint", "driver placa de vídeo wifi", "mintdrivers"),
        Linha("sobre", "Sobre este notebook", "Que computador é, memória, espaço e versão", "este pc modelo marca processador sistema informações sobre windows quanto demora ligar",
              abre=lambda j: j.ir("Sobre este notebook")),
    ]


def nada(_):
    return []


PAGINAS = {
    "Rede e internet": Pagina(pagina_rede, "rede"),
    "Tela": Pagina(pagina_tela, "tela"),
    "Som": Pagina(pagina_som, "som"),
    "Personalização": Pagina(pagina_cores, "cores", palavras="aparência cores tema"),
    "Programas": Pagina(pagina_programas, "programas"),
    "Teclado e mouse": Pagina(pagina_mouse, "teclado"),
    "Conta": Pagina(pagina_conta, "conta"),
    "Segurança": Pagina(pagina_seguranca, "seguranca", cima=topo_da_seguranca, palavras="vírus antivírus proteção firewall seguro está tudo certo cópia backup restaurar pendrive hd disco espaço armazenamento memória cheio"),
    "Atualizações": Pagina(pagina_atualizacoes, "atualizar", cima=lambda j: j.pagina_de_la("atualizar"), palavras="versão nova novidades voltar relatório ajuda windows update"),
    "Volume de cada programa": Pagina(nada, antes="Som", cima=volume_dos_programas),
    "Sobre este notebook": Pagina(pagina_sobre, antes="Atualizações"),
    "Redes por perto": Pagina(nada, antes="Rede e internet", cima=redes_por_perto),
    "Programas e pastas": Pagina(pagina_partes, antes="Personalização"),
    "Barra e dock": Pagina(pagina_barra, antes="Personalização", cima=lugar_da_barra),
    "Tela de ligar": Pagina(nada, antes="Personalização", cima=lambda j: j.pagina_de_la("abertura")),
    "Abrem ao entrar": Pagina(pagina_ao_entrar, antes="Programas", cima=explica_ao_entrar),
    "Fechar programa travado": Pagina(pagina_abertos, antes="Programas", cima=programas_abertos, palavras="gerenciador de tarefas"),
    "Mais ajustes": Pagina(outros_ajustes, antes="Programas"),
    "Teclas que ajudam": Pagina(pagina_teclas, antes="Teclado e mouse"),
    "Trocar a senha": Pagina(nada, antes="Segurança", cima=trocar_senha),
}


BOTAO_DA_CENTRAL = os.path.expanduser("~/.config/xfce4/panel/launcher-7/" + POSICAO.CENTRAL)


def tem_novidade():
    """O atualizar.py põe um ponto no botão da central quando há versão nova. Olhar lá é mais rápido que carregar ele."""
    try:
        with open(BOTAO_DA_CENTRAL, encoding="utf-8") as arq:
            return "/central-nova.svg" in arq.read()
    except OSError:
        return False


def simples(texto):
    """Sem acento e em minúsculas, para a busca. Wi-Fi e wifi são a mesma coisa."""
    return "".join(c for c in unicodedata.normalize("NFD", texto.lower()) if not unicodedata.combining(c)).replace("wi-", "wi")


LIGACAO = set("o a os as um uma de do da dos das em no na nos nas e com para que meu minha".split())
SEM_PESO = set("nao sem por como esta isso quero consigo fica notebook".split())  # também não dizem o assunto, mas "sem som" não é "som"


# ---------- a janela ----------
class Janela(Gtk.ApplicationWindow):
    """As páginas que a central também mostra recebem esta janela no lugar dela: por isso nucleo, segurar, velha, _botao,
    _soltar, posicionar e esconder existem aqui também."""

    def __init__(self, app):
        super().__init__(application=app, title="Configurações")
        self.nucleo = nucleo
        self.velha = self.segurar = self.quer_sair = self.voltando_ondas = self.estreita = False
        self.pagina, self.de_la, self._indice, self._recado, self._marcado = None, {}, None, "", None
        self._fila, self._fazendo, self._cor, self._barra = {}, False, {}, {}  # trocas que ainda não terminaram
        self._largura = 0
        classe(self, "ajustes")
        self.por_icone("org.xfce.settings.manager")
        self.set_position(Gtk.WindowPosition.CENTER)
        self._medida = self.tamanho()
        self.set_default_size(*self._medida)
        self.connect("delete-event", lambda *_: self.fechar())
        self.connect("key-press-event", self._tecla)
        self.connect("size-allocate", self._mediu)

        tudo, sobre = Gtk.Box(), Gtk.Overlay()
        sobre.add(tudo)
        self.add(sobre)
        self.lado = classe(caixa_em_pe(3), "lado")
        self.rolo_do_lado = Gtk.ScrolledWindow(propagate_natural_width=True)
        self.rolo_do_lado.add(self.lado)
        tudo.pack_start(self.rolo_do_lado, False, False, 0)
        self.campo = Gtk.Entry(placeholder_text="O que você quer mudar?")
        self.campo.get_accessible().set_name("Procurar um ajuste")
        self.campo.connect("changed", lambda *_: self.buscar())
        self.campo.connect("activate", lambda *_: self.primeiro(True))

        folha = classe(Gtk.Box(orientation=VERTICAL, width_request=560, height_request=360), "folha")
        self.alto = classe(Gtk.Box(), "busca-no-alto")
        folha.pack_start(self.alto, False, False, 0)
        self.cima = classe(Gtk.Box(spacing=4), "cima")
        folha.pack_start(self.cima, False, False, 0)
        self.rolo = Gtk.ScrolledWindow()
        self.conteudo = classe(caixa_em_pe(), "linhas")
        self.rolo.add(self.conteudo)
        folha.pack_start(self.rolo, True, True, 0)
        tudo.pack_start(folha, True, True, 0)
        self._volta, self._avisos = None, 0
        self.aviso = Gtk.Revealer(halign=Gtk.Align.CENTER, valign=Gtk.Align.END, margin_bottom=8, transition_type=Gtk.RevealerTransitionType.CROSSFADE)
        dentro = classe(Gtk.Box(spacing=16), "volta")
        self.letreiro = rotulo("")
        dentro.pack_start(self.letreiro, True, True, 0)
        dentro.pack_start(acoes(("Desfazer", self.desfazer)), False, False, 0)
        self.aviso.add(dentro)
        sobre.add_overlay(self.aviso)
        sobre.show_all()
        self.montar_lado()
        # achou ou instalou versão nova: o pontinho ao lado de Atualizações acompanha o do botão da central
        self.olho = Gio.File.new_for_path(BOTAO_DA_CENTRAL).monitor_file(Gio.FileMonitorFlags.NONE, None)
        self.olho.connect("changed", lambda *_: tem_novidade() != self._novidade and self.montar_lado())

    def por_icone(self, nome):
        """O mesmo que set_icon_name, com os tamanhos já prontos (veja nucleo.guardada)."""
        tema, prontos = Gtk.IconTheme.get_default(), []
        try:
            for lado in tema.get_icon_sizes(nome):
                achado = tema.lookup_icon(nome, 48 if lado < 0 else lado, 0)
                arquivo = achado.get_filename()
                prontos.append(nucleo.guardada("icone %s %d %d" % (arquivo, os.stat(arquivo).st_mtime_ns, lado), achado.load_icon))
        except (AttributeError, GLib.Error, OSError, TypeError):  # tema sem esse ícone
            prontos = []
        if prontos:
            self.set_icon_list(prontos)
        else:
            self.set_icon_name(nome)

    def tamanho(self):
        area, letras = nucleo.area_livre(), nucleo.letras()
        return min(int(1000 * letras), area.width - 40), min(int(570 * letras), area.height - 80)

    def mudou_letra(self):
        """Com letras maiores a janela cresce junto, sem sair da tela. Senão a lista da esquerda viraria só desenhos.
        Se foi ela que escolheu o tamanho da janela, fica o dela."""
        self.montar_lado()
        if tuple(self.get_size()) == self._medida:
            area, self._medida = nucleo.area_livre(), self.tamanho()
            largura, altura = self._medida
            self.resize(largura, altura)
            self.move(area.x + (area.width - largura) // 2, area.y + (area.height - altura) // 2 - 14)
        GLib.idle_add(lambda: self.arrumar() and False)

    # ---------- o que as páginas da central esperam ----------
    def _botao(self, nome, acao):
        botao = classe(Gtk.Button(label=nome), "energia")
        botao.connect("clicked", acao)
        return botao

    def _soltar(self):
        self.segurar = False
        if self.quer_sair:
            self.destroy()
        return False

    def posicionar(self):
        return False

    def esconder(self):
        return False

    def fechar(self):
        """No meio de uma troca ela some da tela na hora, mas só sai da memória quando terminar."""
        if not (self.segurar or self._fazendo):
            return False
        self.quer_sair = True
        self.hide()
        return True

    # ---------- a coluna da esquerda ----------
    def _mediu(self, _, lugar):
        """Estreita (em metade da tela, por exemplo), a lista fica só com os desenhos e a busca vai para o alto da página."""
        estreita = lugar.width < 900 * nucleo.letras()
        mudou, self.estreita = estreita != self.estreita, estreita
        if mudou:
            GLib.idle_add(lambda: self.montar_lado() and False)
        if lugar.width != self._largura:
            self._largura = lugar.width
            GLib.idle_add(lambda: self.arrumar() and False)

    def arrumar(self):
        for peca in self.conteudo.get_children():
            if hasattr(peca, "arrumar"):
                peca.arrumar()

    def montar_lado(self):
        """Refeita quando muda o tamanho das letras, a cor delas ou a largura da janela."""
        escrevendo = self.campo.has_focus()
        for caixa in (self.lado, self.alto):
            for peca in caixa.get_children():
                caixa.remove(peca)
        self.lado.set_size_request(-1 if self.estreita else int(258 * nucleo.letras()), -1)
        # larga, a lista não prende a largura: senão a janela não encolheria até o ponto em que ela vira só desenhos
        self.rolo_do_lado.set_policy(Gtk.PolicyType.NEVER if self.estreita else Gtk.PolicyType.EXTERNAL, Gtk.PolicyType.AUTOMATIC)
        estilo = self.lado.get_style_context()
        (estilo.add_class if self.estreita else estilo.remove_class)("so-desenhos")
        self.quem = classe(Gtk.Button(margin_bottom=8, tooltip_text="Trocar foto e senha" if self.estreita else None), "quem")
        self.quem.connect("clicked", lambda *_: self.ir("Conta"))
        self.lado.pack_start(self.quem, False, False, 0)
        self.campo.set_margin_bottom(0 if self.estreita else 10)
        (self.alto if self.estreita else self.lado).pack_start(self.campo, self.estreita, True, 0)
        self.alto.set_visible(self.estreita)
        if escrevendo:
            self.campo.grab_focus_without_selecting()
        self.itens, self._novidade = {}, tem_novidade()
        for nome, pagina in PAGINAS.items():
            if pagina.icone:
                item = classe(Gtk.Button(tooltip_text=nome if self.estreita else None), "item")
                item.get_accessible().set_name(nome)
                dentro = Gtk.Box(spacing=13, halign=Gtk.Align.CENTER if self.estreita else Gtk.Align.FILL)
                dentro.pack_start(desenho(pagina.icone), False, False, 0)
                if not self.estreita:
                    dentro.pack_start(rotulo(nome), True, True, 0)
                if nome == "Atualizações" and self._novidade:
                    dentro.pack_end(classe(Gtk.Label(label="●"), "novidade"), False, False, 0)
                item.add(dentro)
                item.connect("clicked", lambda _, n=nome: self.ir(n))
                self.lado.pack_start(item, False, False, 0)
                self.itens[nome] = item
        self.mostrar_quem()
        self.marcar(self._marcado)
        self.lado.show_all()

    def mostrar_quem(self):
        """A foto e o nome no alto. A foto fica redonda num SVG, para não depender de mais um pacote."""
        velho = self.quem.get_child()
        if velho:
            velho.destroy()
        dentro = Gtk.Box(spacing=11)
        rosto = os.path.expanduser("~/.face")

        def pintar_agora():
            bruto = nucleo.ajustar_foto(rosto, 88, 88).save_to_bufferv("png", [], [])[1]
            return nucleo.ler_svg('<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="44" height="44"><clipPath id="r">'
                                  '<circle cx="22" cy="22" r="22"/></clipPath><image width="44" height="44" clip-path="url(#r)" xlink:href="data:image/png;base64,%s"/></svg>'
                                  % base64.b64encode(bruto).decode())

        try:
            dela = os.stat(rosto)
            foto = Gtk.Image.new_from_pixbuf(nucleo.guardada("rosto %d %d" % (dela.st_mtime_ns, dela.st_size), pintar_agora))
        except (GLib.Error, OSError):  # a pessoa não escolheu nenhuma
            foto = desenho("conta", 40)
        dentro.pack_start(foto, False, False, 0)
        if not self.estreita:
            nomes = Gtk.Box(orientation=VERTICAL, valign=Gtk.Align.CENTER)
            nome = GLib.get_real_name()
            nomes.pack_start(rotulo(GLib.get_user_name().capitalize() if nome in ("", "Unknown") else nome, "nome"), False, False, 0)
            nomes.pack_start(rotulo("Trocar foto e senha", "dica"), False, False, 0)
            dentro.pack_start(nomes, True, True, 0)
        self.quem.add(dentro)
        self.quem.show_all()

    def marcar(self, nome):
        self._marcado = nome
        for qual, item in self.itens.items():
            estilo = item.get_style_context()
            (estilo.add_class if qual == nome else estilo.remove_class)("aqui")

    # ---------- a folha ----------
    def cartao(self, linha, onde=""):
        """onde: na busca, o nome da página fica no lugar da dica. O que só mostra um valor mostra os dois, e clicar leva à página."""
        so_mostra = onde and not linha.controle and not linha.abre
        if so_mostra:
            linha = dataclasses.replace(linha, abre=lambda janela: janela.ir(onde))
        corpo = Gtk.Box(spacing=14)
        if linha.imagem:
            icone = Gtk.Image.new_from_gicon(linha.imagem, Gtk.IconSize.LARGE_TOOLBAR)
            icone.set_pixel_size(24)
        else:
            icone = desenho(linha.icone, 22)
        corpo.pack_start(icone, False, False, 0)
        textos = Gtk.Box(orientation=VERTICAL, spacing=1, valign=Gtk.Align.CENTER, margin_top=8, margin_bottom=8)
        textos.pack_start(rotulo(linha.nome, "nome", quebra=True), False, False, 0)
        dica = rotulo("", "dica", quebra=True)
        dica.set_no_show_all(True)
        textos.pack_start(dica, False, False, 0)
        corpo.pack_start(textos, True, True, 0)

        def diz(texto):
            dica.set_text(" · ".join(parte for parte in (onde, texto) if parte))
            dica.set_visible(bool(onde or texto))

        diz("" if onde and not so_mostra else linha.dica)
        if linha.controle:
            controle = linha.controle(self, diz)
            if isinstance(controle, (Gtk.Switch, Gtk.Scale)):
                controle.get_accessible().set_name(linha.nome)
            corpo.pack_end(controle, False, False, 0)
        if linha.abre:
            corpo.pack_end(desenho("vai", 16, "texto2"), False, False, 0)
            peca = Gtk.Button()
            peca.add(corpo)
            peca.connect("clicked", lambda *_: linha.abre(self))
            classe(peca, "linha")
        else:
            peca = classe(corpo, "cartao")
        peca.dica = dica

        def arrumar():
            """Se as letras ficariam espremidas ao lado do controle, ele desce para baixo delas."""
            embaixo = self.sobra() - controle.get_preferred_width()[1] < 190 * nucleo.letras()
            novo = textos if embaixo else corpo
            if controle.get_parent() != novo:
                controle.get_parent().remove(controle)
                controle.set_halign(Gtk.Align.START if embaixo else Gtk.Align.FILL)
                novo.pack_end(controle, False, False, 6 if embaixo else 0)

        peca.arrumar = arrumar if linha.controle else lambda: None
        return peca

    def sobra(self):
        """A largura que as letras e o controle de um cartão dividem: a da janela sem a lista, as margens e o desenho."""
        largura = self.get_allocated_width() if self.get_realized() else self.get_default_size()[0]
        return largura - (56 if self.estreita else 258 * nucleo.letras() + 24) - 142

    def titulo(self, nome, antes=None):
        esvaziar(self.cima)
        if antes:
            volta = classe(Gtk.Button(label=antes, tooltip_text="Voltar"), "antes")
            volta.connect("clicked", lambda *_: self.ir(antes))
            self.cima.pack_start(volta, False, False, 0)
            self.cima.pack_start(desenho("vai", 20, "texto2"), False, False, 0)
        texto = rotulo(nome, "titulo")
        texto.set_margin_start(6)
        self.cima.pack_start(texto, True, True, 0)
        self.cima.show_all()

    def esvaziar_folha(self):
        """A página de Atualizações e a Tela de ligar ficam guardadas: podem estar no meio de um trabalho."""
        for peca in self.conteudo.get_children():
            if peca in self.de_la.values():
                self.conteudo.remove(peca)
            else:
                peca.destroy()

    def linhas(self, nome):
        return [linha for linha in PAGINAS[nome].linhas(self) if linha.aqui]

    def ir(self, nome, no_alto=True):
        nome = nome if nome in PAGINAS else "Personalização"
        pagina, self.pagina = PAGINAS[nome], nome
        evento = Gtk.get_current_event()
        if evento and evento.type == Gdk.EventType.BUTTON_RELEASE:  # digitou na busca e clicou no resultado: o contorno do teclado confundiria
            self.set_focus_visible(False)
        if self.campo.get_text():  # sair da busca chama ir() de novo, com o campo já vazio
            self.campo.set_text("")
            return
        pelo_teclado = self.get_focus_visible() and not self._no_lado()
        self.marcar(pagina.antes or nome)
        self.titulo(nome, pagina.antes)
        self.esvaziar_folha()
        if self._recado:
            self.conteudo.pack_start(classe(rotulo(self._recado, quebra=True), "recado"), False, False, 0)
            self._recado = ""
        if pagina.cima:
            self.conteudo.pack_start(pagina.cima(self), False, False, 0)
        for linha in self.linhas(nome):
            self.conteudo.pack_start(self.cartao(linha), False, False, 0)
        self.conteudo.show_all()
        self.arrumar()
        if no_alto:
            self.rolo.get_vadjustment().set_value(0)
        if pelo_teclado and self.get_visible():  # quem anda pelo teclado não pode ficar perdido quando a página muda
            self.conteudo.child_focus(Gtk.DirectionType.TAB_FORWARD)

    def _no_lado(self):
        foco = self.get_focus()
        return bool(foco and foco.is_ancestor(self.lado))

    def refazer(self, recado=""):
        """Lê tudo de novo sem sair do lugar."""
        self._recado = recado
        self.mostrar_quem()
        if self.campo.get_text():
            self.buscar()
        elif self.pagina:
            self.ir(self.pagina, no_alto=bool(recado))

    def pagina_de_la(self, arquivo):
        """Montada uma vez só. Daí em diante é ela que esconde e mostra os próprios botões."""
        if arquivo not in self.de_la:
            extra = nucleo.carregar_extra(arquivo)
            pagina = self.de_la[arquivo] = classe(extra.pagina(self) if extra else rotulo("Esta parte não abriu.", "dica"), "de-la")
            pagina.show_all()
            pagina.set_no_show_all(True)
        return self.de_la[arquivo]

    # ---------- busca ----------
    def indice(self):
        """[(todas as palavras, as do nome, as que põem na frente, linha, página)]. Montado na primeira busca."""
        if self._indice is None:
            self._indice = []
            for nome, pagina in PAGINAS.items():
                if pagina.palavras:
                    self._indice.append((nome + " " + pagina.palavras, nome, Linha(pagina.icone, nome, abre=lambda j, n=nome: j.ir(n)), "Página inteira"))
                self._indice += [(" ".join((linha.nome, linha.dica, linha.palavras, nome)), linha.nome, linha, nome) for linha in self.linhas(nome)]
            corta = lambda texto: set(re.split(r"\W+", simples(texto))) - {""}  # noqa: E731
            self._indice = [(corta(palavras), corta(nome), corta(nome) & corta(linha.palavras), linha, onde) for palavras, nome, linha, onde in self._indice]
        return self._indice

    def achar(self, procura):
        """As linhas que têm todas as palavras. Se não houver, vale o começo delas (atualização e atualizações); se ainda
        não houver, as linhas que têm mais palavras do que a pessoa escreveu, para dar certo com uma frase inteira."""
        procura = [p for p in procura if p not in LIGACAO] or procura
        for corta, todas in ((False, True), (True, True), (True, False)):
            if not todas:
                procura = [p for p in procura if len(p) > 2 and p not in SEM_PESO]
            comecos = [p[:max(4, len(p) - 2)] if corta else p for p in procura]
            achados = []
            for n, (palavras, nome, fortes, linha, onde) in enumerate(self.indice()):
                tem = lambda onde_olhar, p: any(palavra.startswith(p) for palavra in onde_olhar)  # noqa: E731
                acertos = sum(tem(palavras, p) for p in comecos)
                if acertos and (acertos == len(comecos) or not todas):
                    achados.append((-acertos, onde in ("Mais ajustes", "Teclas que ajudam"), not tem(fortes, comecos[0]), not tem(nome, comecos[0]),
                                    onde == "Página inteira", n, linha, onde))
            if achados:
                achados.sort(key=lambda a: a[:6])
                return [a[6:] for a in achados if a[0] == achados[0][0]][:12]
        return []

    def buscar(self):
        procura = [p for p in re.split(r"\W+", simples(self.campo.get_text())) if p]
        if not procura:
            self.ir(self.pagina)
            return
        self.marcar(None)
        self.titulo("Resultados para “%s”" % self.campo.get_text().strip())
        self.esvaziar_folha()
        achados = self.achar(procura)
        for linha, onde in achados:
            self.conteudo.pack_start(self.cartao(linha, onde), False, False, 0)
        if not achados:
            self.conteudo.pack_start(rotulo("Não achei nada com esse nome. Tente uma palavra só, como som, letra ou senha.", "dica", quebra=True), False, False, 0)
        self.conteudo.show_all()
        self.arrumar()
        self.rolo.get_vadjustment().set_value(0)

    def primeiro(self, usar=False):
        """Enter na busca usa o primeiro resultado; a seta para baixo só para nele."""
        achados = self.conteudo.get_children()
        if usar and self.campo.get_text() and achados and isinstance(achados[0], Gtk.Button):
            achados[0].clicked()
        elif self.campo.get_text():
            self.conteudo.child_focus(Gtk.DirectionType.TAB_FORWARD)

    def _tecla(self, _, evento):
        """Começou a digitar em qualquer lugar: vai para a busca, como no Windows."""
        if evento.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK | Gdk.ModifierType.SUPER_MASK):
            if evento.state & Gdk.ModifierType.CONTROL_MASK and evento.keyval == Gdk.KEY_f:
                self.campo.grab_focus()
                return True
            if evento.state & Gdk.ModifierType.CONTROL_MASK and evento.keyval == Gdk.KEY_z and self.aviso.get_reveal_child():
                self.desfazer()
                return True
            return False
        if evento.keyval == Gdk.KEY_Escape:
            antes = self.pagina and PAGINAS[self.pagina].antes
            if self.campo.get_text():
                self.campo.set_text("")
            elif antes:
                self.ir(antes)
            return True
        if evento.keyval == Gdk.KEY_Down and self.campo.has_focus() and self.campo.get_text():
            self.primeiro()
            return True
        letra = Gdk.keyval_to_unicode(evento.keyval)
        if letra > 32 and not isinstance(self.get_focus(), Gtk.Entry):
            self.campo.grab_focus_without_selecting()
            self.campo.set_position(-1)
        return False

    # ---------- trocas que levam um tempinho ----------
    def fazer(self, tipo, comando):
        """tipo: cor ou barra. Uma troca de cada vez, porque as duas mexem na mesma barra; clicando rápido, vale a última."""
        self._fila[tipo] = comando
        if not self._fazendo:
            self._proxima(True)

    def _proxima(self, certo, *_):
        self._fazendo = bool(self._fila)
        if self._fila:
            nucleo.rodar(self._fila.pop(next(iter(self._fila))), self._proxima)
            return
        self._cor, self._barra, self.voltando_ondas = {}, {}, False
        if self.quer_sair:
            if not self.segurar:
                self.destroy()
        elif certo:
            self.mostrar_volta()
        else:
            self._volta = None
            self.get_application().usar_paleta(self.quer_cor())  # volta para a cor que vale
            self.montar_lado()
            cheio = shutil.disk_usage(AQUI).free < 2e6  # sem espaço, nada mais muda no notebook
            self.refazer("O HD está cheio, por isso não mudou. Apague vídeos que não usa mais e esvazie a lixeira." if cheio
                         else "Não consegui mudar agora. Tente de novo daqui a pouco.")

    # ---------- desfazer ----------
    def lembrar(self, nome, antes, volta):
        """Guarda como estava. volta: recebe o antes. Clicando rápido em várias, vale o que havia antes da primeira."""
        if self._fazendo and self._volta and self._volta[0] == nome:
            antes = dict(antes, **self._volta[1])
        self._volta = (nome, antes, volta)
        self._avisos += 1  # o relógio do aviso anterior não vale para este
        self.aviso.set_reveal_child(False)

    def esquecer(self):
        self._volta = None
        self.aviso.set_reveal_child(False)

    def mostrar_volta(self):
        """O botão Desfazer aparece quando a troca termina, e fica quinze segundos: em dez, quem parou para pensar perdeu."""
        if not self._volta or self._fazendo:
            return
        self._avisos += 1
        self.letreiro.set_text(self._volta[0])
        self.aviso.set_reveal_child(True)
        GLib.timeout_add_seconds(15, self.passou_a_hora, self._avisos)

    def passou_a_hora(self, vez):
        if vez == self._avisos:
            self.esquecer()
        return False

    def desfazer(self):
        if self.aviso.get_reveal_child():
            (_, antes, volta), self._volta = self._volta, None
            self.aviso.set_reveal_child(False)
            volta(antes)
            self.set_focus_visible(False)  # com Ctrl + Z o contorno do teclado ia para a primeira cor, e pareciam duas marcadas
            self.refazer()

    def quer_cor(self):
        return dict(nucleo.ler_ajustes(), **self._cor)

    def pintar(self, ondas=False, lembrar=True, **mudou):
        """mudou: cor, claro, programas, pastas ou da_foto."""
        antes = self.quer_cor()
        claro = bool(antes.get("claro"))
        if mudou and lembrar:
            self.lembrar("Cor trocada", {campo: antes.get(campo) for campo in mudou}, lambda antes: self.pintar(lembrar=False, **antes))
        self._cor.update(mudou)
        self.voltando_ondas = self.voltando_ondas or ondas
        quer = self.quer_cor()
        self.get_application().usar_paleta(quer)
        self.fazer("cor", nucleo.comando_da_cor(quer, self.voltando_ondas))
        if claro != bool(quer.get("claro")):  # os desenhos acompanham a cor das letras
            GLib.idle_add(lambda: (self.montar_lado(), self.refazer()) and False)

    def quer_barra(self):
        return dict(zip(("posicao", "tamanho", "esconder", "barra"), POSICAO.escolha(dict(nucleo.ler_ajustes(), **self._barra))))

    def mudar_barra(self, lembrar=True, **mudou):
        """mudou: os nomes com que o posicao.py guarda as escolhas. Quem mexe nos painéis é sempre ele."""
        if mudou and lembrar:
            era = self.quer_barra()
            antes = {"posicao": era["posicao"], "tamanho": era["tamanho"], "estilo_barra": era["barra"], "esconder_dock": era["esconder"]}
            self.lembrar("Barra trocada", {campo: antes.get(campo, True) for campo in mudou}, lambda antes: self.mudar_barra(lembrar=False, **antes))
        self._barra.update(mudou)
        quer = self.quer_barra()
        self.fazer("barra", [sys.executable, AQUI + "/posicao.py", "--aplicar", quer["posicao"], "--tamanho", str(quer["tamanho"]), "--barra", quer["barra"]]
                   + (["--esconder", list(POSICAO.ESCONDER)[quer["esconder"]]] if "escolheu_esconder" in self._barra else []))


class App(Gtk.Application):
    def __init__(self, **opcoes):
        super().__init__(application_id=ID, flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE, **opcoes)
        self.janela = None

    def do_startup(self):
        Gtk.Application.do_startup(self)
        self.estilo = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), self.estilo, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
        self.usar_paleta(nucleo.ler_ajustes())
        Gtk.Settings.get_default().connect("notify::gtk-xft-dpi", lambda *_: self.mudou_letra())

    def usar_paleta(self, ajustes):
        TONS.update(nucleo.paleta(ajustes["cor"], bool(ajustes.get("claro"))))
        self.estilo.load_from_data(nucleo.pintar(CSS, TONS).encode())
        if self.janela:  # a letra apagada da busca só troca de cor quando o texto dela muda
            for texto in ("", self.janela.campo.get_placeholder_text()):
                self.janela.campo.set_placeholder_text(texto)

    def mudou_letra(self):
        self.usar_paleta(self.janela.quer_cor() if self.janela else nucleo.ler_ajustes())
        if self.janela:
            self.janela.mudou_letra()

    def do_command_line(self, chamada):
        pedida = simples(" ".join(chamada.get_arguments()[1:]))
        pagina = next((nome for nome in PAGINAS if simples(nome) == pedida), None)
        if not self.janela:
            self.janela = Janela(self)
            self.janela.connect("destroy", lambda *_: setattr(self, "janela", None))
            pagina = pagina or "Personalização"
        self.janela.quer_sair = False  # fechou no meio de uma troca e abriu de novo
        if pagina:
            self.janela.ir(pagina)
        self.janela.present_with_time(Gtk.get_current_event_time())
        return 0


def provar():
    aplicativo = App()
    aplicativo.set_flags(Gio.ApplicationFlags.NON_UNIQUE | Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
    aplicativo.register(None)
    for claro in (False, True):
        for _, cor, *_ in nucleo.CORES:
            aplicativo.usar_paleta({"cor": cor, "claro": claro})
    janela, faltou = Janela(aplicativo), [nome for nome in ("posicao", "seguranca", "atualizar") if not nucleo.carregar_extra(nome)]
    if os.path.exists(AQUI + "/abertura.py") and not nucleo.carregar_extra("abertura"):  # há notebook em que quem montou tirou esta
        faltou.append("abertura")
    for nome in PAGINAS:
        janela.ir(nome)
    janela.campo.set_text("senha")
    if not janela.conteudo.get_children():
        faltou.append("a busca")
    if faltou:
        print("Não abriu: " + ", ".join(faltou))
    return 1 if faltou else 0


if __name__ == "__main__":
    GLib.set_prgname("xfce-settings-manager")  # o nome do atalho: é por ele que a dock marca o ícone de Configurações como aberto
    Gdk.set_program_class("xfce-settings-manager")
    sys.exit(provar() if "--provar" in sys.argv else App().run(sys.argv))
