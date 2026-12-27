"""Página "Tela de ligar" de Configurações: a foto e a frase que aparecem enquanto o notebook liga, no lugar da logo.

O que a pessoa escreve e a foto ficam só neste notebook (GUARDADO), nunca no kit. Aqui só se faz a imagem, com o fundo da
tela de bloqueio; quem põe no lugar, com a senha, é o kit-sistema (abertura/instalar-abertura.sh).
"""
import base64
import html
import json
import os
import sys

GUARDADO = os.path.expanduser("~/.local/share/kit-abertura")  # não apaga numa atualização nem entra no relatório
SISTEMA = "/usr/local/sbin/kit-sistema"
INSTALADA = "/usr/share/plymouth/themes/kit-abertura/abertura.png"
FIXA = "/etc/kit-notebook/abertura-fixa"  # quem montou o notebook escolheu a abertura: a opção não aparece
PRECISA = (SISTEMA, "/usr/lib/x86_64-linux-gnu/plymouth/script.so", "/usr/sbin/mkinitramfs", "/boot/initrd.img")


def da():
    """Este notebook liga do jeito que o kit conhece? E a parte do sistema já é a que sabe fazer isto?"""
    if os.path.exists(FIXA):
        return False
    try:
        with open(SISTEMA, encoding="utf-8") as arq:
            return "--abertura" in arq.read() and all(os.path.exists(c) for c in PRECISA)
    except OSError:
        return False


def ler():
    try:
        with open(GUARDADO + "/escolhas.json", encoding="utf-8") as arq:
            dados = json.load(arq)
        return {nome: str(dados.get(nome, "")) for nome in ("frase", "embaixo")}
    except (OSError, ValueError, AttributeError):
        return {"frase": "", "embaixo": ""}


def imagem(nucleo, frase, embaixo, foto):
    """A imagem inteira, do tamanho da tela. foto: caminho ou None."""
    from gi.repository import GdkPixbuf, Gio, GLib
    larg, alt = nucleo.tamanho_da_tela()
    dentro = lambda bruto, tipo: "data:image/%s;base64,%s" % (tipo, base64.b64encode(bruto).decode())  # noqa: E731
    try:
        fundo = nucleo.ajustar_foto(nucleo.BLOQUEIO + "/fundo.png", 1366, 768)
    except GLib.Error:
        fundo = None
    partes = ['<rect width="1366" height="768" fill="#0b172f"/>']
    if fundo:
        partes.append('<image width="1366" height="768" xlink:href="%s"/>' % dentro(fundo.save_to_bufferv("jpeg", ["quality"], ["92"])[1], "jpeg"))
    # escurece atrás das letras: a foto do fundo pode ser clara
    partes.append('<rect width="1366" height="768" fill="url(#sombra)"/>')
    if foto:
        rosto = nucleo.ajustar_foto(foto, 380, 380).save_to_bufferv("jpeg", ["quality"], ["94"])[1]
        partes.append('<circle cx="683" cy="282" r="98" fill="#ffffff"/>'
                      '<image x="590" y="189" width="186" height="186" clip-path="url(#bola)" xlink:href="%s"/>' % dentro(rosto, "jpeg"))
    primeira, _, resto = frase.strip().partition(" ")
    tamanho = min(72, int(72 * 24 / max(1, len(frase))))
    meio = 436 if foto else 380
    partes.append('<text x="683" y="%d" font-size="%d" text-anchor="middle" xml:space="preserve"><tspan font-weight="700">%s</tspan>'
                  '<tspan font-weight="300">%s</tspan></text>' % (meio + tamanho // 3, tamanho, html.escape(primeira), html.escape(" " + resto if resto else "")))
    partes.append('<text x="683" y="%d" font-size="%d" text-anchor="middle" font-weight="300">%s</text>' % (
        meio + 81, min(28, int(28 * 70 / max(1, len(embaixo)))), html.escape(embaixo.strip())))
    svg = ('<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="%d" height="%d" viewBox="0 0 1366 768" '
           'preserveAspectRatio="xMidYMid slice" font-family="Ubuntu, Noto Sans, Sans" fill="#ffffff"><defs>'
           '<radialGradient id="sombra" cx=".5" cy=".5" r=".6"><stop offset="0" stop-color="#050b1a" stop-opacity=".62"/>'
           '<stop offset="1" stop-color="#050b1a" stop-opacity=".12"/></radialGradient>'
           '<clipPath id="bola"><circle cx="683" cy="282" r="93"/></clipPath></defs>%s</svg>' % (larg, alt, "".join(partes)))
    fluxo = Gio.MemoryInputStream.new_from_bytes(GLib.Bytes.new(svg.encode()))
    return GdkPixbuf.Pixbuf.new_from_stream(fluxo, None)


def pagina(janela):
    """O que aparece em Configurações > Tela de ligar. janela: a de Configurações."""
    from gi.repository import GdkPixbuf, GLib, Gtk, Pango
    nucleo = janela.nucleo
    fora = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=9)
    estado = {"foto": None, "espera": 0, "trabalhando": False}

    def rotulo(texto, classe):
        peca = Gtk.Label(label=texto, xalign=0, wrap=True, wrap_mode=Pango.WrapMode.WORD_CHAR, max_width_chars=1, hexpand=True)
        peca.get_style_context().add_class(classe)
        return peca

    def cartao(**opcoes):
        caixa = Gtk.Box(**opcoes)
        caixa.get_style_context().add_class("controles")
        fora.pack_start(caixa, False, False, 0)
        return caixa

    def campo(nome, exemplo, limite):
        lado.pack_start(rotulo(nome, "nome"), False, False, 0)
        entrada = Gtk.Entry(placeholder_text=exemplo, max_length=limite, margin_bottom=6)
        entrada.get_accessible().set_name(nome)
        entrada.connect("changed", lambda *_: mudou())
        lado.pack_start(entrada, False, False, 0)
        return entrada

    alto = cartao(spacing=18)
    amostra = Gtk.Image(valign=Gtk.Align.START, halign=Gtk.Align.START)
    alto.pack_start(amostra, False, False, 0)
    lado = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=5)
    alto.pack_start(lado, True, True, 0)
    # com a janela estreita, o que se escreve passa para baixo da amostra
    fora.arrumar = lambda: alto.set_orientation(
        Gtk.Orientation.VERTICAL if janela.sobra() < 495 * nucleo.letras() else Gtk.Orientation.HORIZONTAL)
    cima = campo("Frase ao ligar", "Escreva aqui", 40)
    baixo = campo("Embaixo dela", "Se quiser", 80)
    fotos = Gtk.Box(spacing=8)
    fotos.pack_start(janela._botao("Escolher foto", lambda *_: escolher()), False, False, 0)
    sem_foto = janela._botao("Sem foto", lambda *_: (estado.update(foto=None), desenhar()))
    fotos.pack_start(sem_foto, False, False, 0)
    lado.pack_start(fotos, False, False, 0)

    fim = cartao(spacing=12)
    roda = Gtk.Spinner(no_show_all=True)
    fim.pack_start(roda, False, False, 0)
    explica = rotulo(EXPLICA, "dica")
    explica.set_valign(Gtk.Align.CENTER)
    fim.pack_start(explica, True, True, 0)
    tirar = janela._botao("Voltar à logo de antes", lambda *_: mandar("tirar"))
    usar = janela._botao("Usar ao ligar", lambda *_: por())
    usar.get_style_context().add_class("principal")
    for botao in (usar, tirar):
        botao.set_valign(Gtk.Align.CENTER)
        fim.pack_end(botao, False, False, 0)

    def mudou():
        if estado["espera"]:
            GLib.source_remove(estado["espera"])
        estado["espera"] = GLib.timeout_add(400, desenhar)

    def desenhar():
        estado["espera"] = 0
        erro = None
        try:
            pronta = imagem(nucleo, cima.get_text(), baixo.get_text(), estado["foto"])
            amostra.set_from_pixbuf(pronta.scale_simple(300, round(300 * pronta.get_height() / pronta.get_width()), GdkPixbuf.InterpType.BILINEAR))
        except GLib.Error:
            erro = "Não consegui usar essa foto."
            estado["foto"] = None
        sem_foto.set_sensitive(bool(estado["foto"]))
        usar.set_sensitive(bool(cima.get_text().strip() or estado["foto"]))
        if not estado["trabalhando"]:
            explica.set_text(erro or EXPLICA)
        return False

    def escolher():
        escolhida = nucleo.escolher_foto(janela, "Foto da tela de ligar")
        if escolhida:
            estado["foto"] = escolhida
            desenhar()

    def guardar(frase, embaixo, foto):
        """foto: caminho ou None. A de antes fica guardada ao lado."""
        nucleo.gravar(GUARDADO + "/escolhas.json", json.dumps({"frase": frase, "embaixo": embaixo}, ensure_ascii=False))
        dela = GUARDADO + "/foto.jpg"
        if foto:
            nucleo.gravar(dela, nucleo.ajustar_foto(foto, 380, 380).save_to_bufferv("jpeg", ["quality"], ["94"])[1])
        elif os.path.exists(dela):
            os.replace(dela, GUARDADO + "/foto-de-antes.jpg")
        return dela if foto else None

    def por():
        try:
            foto = guardar(cima.get_text(), baixo.get_text(), estado["foto"])
            nucleo.gravar(GUARDADO + "/abertura.png", imagem(nucleo, cima.get_text(), baixo.get_text(), foto).save_to_bufferv("png", [], [])[1])
        except (GLib.Error, OSError):
            explica.set_text("Não consegui fazer a imagem.")
            return
        mandar(GUARDADO + "/abertura.png")

    def trabalhar(sim):
        estado["trabalhando"] = janela.segurar = sim
        roda.set_property("active", sim)
        roda.set_visible(sim)
        for peca in (alto, usar, tirar):
            peca.set_sensitive(not sim)

    def mandar(o_que):
        """Pede a senha e espera. Refazer a hora de ligar leva alguns minutos num HD comum."""
        with open(nucleo.PASTA + "/versao.json", encoding="utf-8") as arq:
            pacote = "%s/versoes/%d/.pacote" % (nucleo.PASTA, json.load(arq)["numero"])
        trabalhar(True)
        explica.set_text("Digite a senha na janela que vai abrir. Depois leva alguns minutos: não desligue nem solte o cabo.")

        def pronto(certo, texto):
            if certo and o_que == "tirar":  # a página volta ao começo, para a amostra não mostrar o que já saiu
                guardar("", "", None)
            trabalhar(False)
            abriu()
            explica.set_text("Pronto! Aparece na próxima vez que ligar." if certo and o_que != "tirar" else
                             "Pronto, voltou a logo de antes." if certo else (texto.splitlines() or ["Não mudei nada."])[-1])
            janela._soltar()

        nucleo.rodar(["pkexec", SISTEMA, "--abertura", pacote, o_que], pronto)

    def abriu(*_):
        if estado["trabalhando"]:
            return
        dados = ler()
        cima.set_text(dados["frase"])
        baixo.set_text(dados["embaixo"])
        if estado["espera"]:
            GLib.source_remove(estado["espera"])
        estado["foto"] = GUARDADO + "/foto.jpg" if os.path.exists(GUARDADO + "/foto.jpg") else None
        tirar.set_visible(os.path.exists(INSTALADA))
        desenhar()

    fora.connect("map", abriu)
    return fora


EXPLICA = "Fica só neste notebook. O fundo é a foto da tela de bloqueio."

if __name__ == "__main__":  # abertura.py FRASE EMBAIXO FOTO SAIDA.png: só faz a imagem, para testar
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import importlib.util
    guia = importlib.util.spec_from_file_location("nucleo", os.path.dirname(os.path.abspath(__file__)) + "/central-rapida.py")
    nucleo_ = importlib.util.module_from_spec(guia)
    guia.loader.exec_module(nucleo_)
    imagem(nucleo_, sys.argv[1], sys.argv[2], sys.argv[3] or None).savev(sys.argv[4], "png", [], [])
