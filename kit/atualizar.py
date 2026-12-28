#!/usr/bin/env python3
"""Atualizações do kit: confere se há versão nova, instala e volta atrás.

É a página "Atualizações" da central rápida e da janela de Configurações. Pela linha de comando:
  atualizar.py --conferir    pergunta na internet se há versão nova (--avisar mostra um aviso)
  atualizar.py --instalar    baixa, confere e instala a versão nova
  atualizar.py --voltar      volta para a versão de antes
  atualizar.py --retomar     desfaz uma troca cortada no meio (falta de luz)
  atualizar.py --relatorio   escreve um relatório na área de trabalho, para quem for ajudar

Segurança:
- só aceita pacote assinado com a chave do kit, com número maior que o instalado e vindo de ENDERECO por HTTPS;
- nada é instalado sem a pessoa apertar o botão;
- a versão nova é montada e testada ao lado da antiga, que fica guardada para voltar;
- a parte que muda o sistema passa pelo /usr/local/sbin/kit-sistema, que confere a assinatura de novo e pede a senha.
"""
import ast
import contextlib
import datetime
import errno
import fcntl
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import zipfile

NOME = "Atualizações"
DICA = "Novidades"
ENDERECO = "https://raw.githubusercontent.com/francescoferreirapereira-cloud/mint-para-pc-antigo/main/publicado/"
PASTA = os.path.expanduser("~/.local/share/kit-visual")
VERSOES = PASTA + "/versoes"
INSTALADA = PASTA + "/versao.json"
NO_MEIO = VERSOES + "/no-meio.json"  # existe só durante a troca: se sobrar, a troca foi cortada
FALHOU = VERSOES + "/ultima-falha.json"
AO_ENTRAR = os.path.expanduser("~/.config/autostart/kit-retomar.desktop")  # também só existe durante a troca
CONFERIDO = os.path.expanduser("~/.cache/kit-visual/conferido.json")
REGISTRO = PASTA + "/atualizacoes.txt"
CONTADO = VERSOES + "/ja-contei.json"  # a versão que a pessoa já sabe que entrou
CHAVES = ("/etc/kit-notebook/chave", os.path.join(os.path.dirname(os.path.abspath(__file__)), "chave"))
SISTEMA = "/usr/local/sbin/kit-sistema"
FEITO_NO_SISTEMA = "/var/lib/kit-notebook/sistema.json"
BOTAO = os.path.expanduser("~/.config/xfce4/panel/launcher-7/br.kit.CentralRapida.desktop")  # o da central, na barra
PRECISA_DELA = ("nova", "falta-senha", "recusada")
# parte que precisa de senha: arquivo que mostra que ela está instalada
PARTES = {"atualizador": SISTEMA, "desempenho": "/etc/tmpfiles.d/kit-zswap.conf",
          "tela-de-bloqueio": "/etc/lightdm/lightdm-gtk-greeter.conf.d/90-kit-visual.conf",
          "seguranca": "/var/lib/kit-seguranca/estado",
          "abertura": "/usr/share/plymouth/themes/kit-abertura/abertura.png"}
NOMES = {"atualizador": "atualizador", "desempenho": "desempenho", "tela-de-bloqueio": "tela de bloqueio", "seguranca": "segurança",
         "abertura": "tela de ligar"}
LIMITE = 8 * 1024 * 1024
HORAS = 20  # não pergunta na internet mais que uma vez por dia sozinho


class Recusado(Exception):
    """O pacote não passou na conferência. Nada foi mudado."""


def diz(texto):
    print(texto, flush=True)


def ler(caminho):
    try:
        with open(caminho, encoding="utf-8") as arq:
            dados = json.load(arq)
        return dados if isinstance(dados, dict) else {}
    except (OSError, ValueError):
        return {}


def gravar(caminho, conteudo):
    """Grava inteiro ou não grava: aguenta falta de luz no meio."""
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    if isinstance(conteudo, dict):
        conteudo = json.dumps(conteudo, ensure_ascii=False, indent=1)
    if isinstance(conteudo, str):
        conteudo = conteudo.encode()
    novo = "%s.%d.novo" % (caminho, os.getpid())
    with open(novo, "wb") as arq:
        arq.write(conteudo)
        arq.flush()
        os.fsync(arq.fileno())
    os.replace(novo, caminho)


def anotar(texto):
    with open(REGISTRO, "a", encoding="utf-8") as arq:
        arq.write("%s  %s\n" % (datetime.datetime.now().strftime("%d/%m/%Y %H:%M"), texto))


@contextlib.contextmanager
def trava():
    os.makedirs(VERSOES, exist_ok=True)
    pasta = os.open(VERSOES, os.O_RDONLY)
    try:
        try:
            fcntl.flock(pasta, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise Recusado("Já tem uma atualização andando. Espere terminar.") from None
        yield
    finally:
        os.close(pasta)


# ---------- internet e assinatura ----------
def baixar(nome, limite=LIMITE):
    import urllib.request  # só aqui: a central carrega este arquivo cada vez que abre, e quase nunca baixa nada
    pedido = urllib.request.Request(os.environ.get("KIT_ENDERECO", ENDERECO) + nome,
                                    headers={"User-Agent": "kit-notebook", "Cache-Control": "no-cache"})
    with urllib.request.urlopen(pedido, timeout=20) as resposta:
        dados = resposta.read(limite + 1)
    if len(dados) > limite:
        raise Recusado("O arquivo baixado é grande demais. Não instalei.")
    return dados


def assinatura_vale(dados, assinatura):
    chave = next((c for c in CHAVES if os.path.exists(c)), None)
    if not chave:
        return False
    with tempfile.TemporaryDirectory() as pasta:
        with open(pasta + "/assinatura", "wb") as arq:
            arq.write(assinatura)
        feito = subprocess.run(["ssh-keygen", "-Y", "verify", "-f", chave, "-I", "kit-notebook", "-n", "kit-notebook",
                                "-s", pasta + "/assinatura"], input=dados, capture_output=True)
    return feito.returncode == 0


def abrir_versao(bruto, assinatura):
    """Confere a assinatura antes de olhar o conteúdo."""
    if not assinatura_vale(bruto, assinatura):
        raise Recusado("Achei um arquivo que não foi assinado pelo kit. Não instalei. Avise quem cuida do notebook.")
    versao = json.loads(bruto)
    if not (isinstance(versao.get("numero"), int) and re.fullmatch(r"[0-9a-f]{64}", str(versao.get("sha256")))
            and re.fullmatch(r"kit-\d+\.zip", str(versao.get("arquivo")))):
        raise Recusado("A versão nova veio com dados errados. Não instalei.")
    return versao


def buscar():
    bruto, assinatura = baixar("versao.json", 65536), baixar("versao.json.sig", 65536)
    return abrir_versao(bruto, assinatura), bruto, assinatura


def instalada():
    return ler(INSTALADA).get("numero", 0)


def conferir(agora=False):
    """Diz o que há de novo. Sem agora=True, usa a resposta guardada enquanto ela for do dia."""
    guardado = ler(CONFERIDO)
    if agora or time.time() - guardado.get("quando", 0) > HORAS * 3600:
        try:
            versao, _, _ = buscar()
            guardado = {"quando": time.time(), "versao": versao}
        except Recusado as erro:
            guardado = {"quando": time.time(), "problema": str(erro)}
        except (OSError, ValueError):
            return dict(situacao(guardado), estado="sem-internet") if agora else situacao(guardado)
        gravar(CONFERIDO, guardado)
    return situacao(guardado)


def situacao(guardado=None):
    """em-dia, nova, falhou, falta-senha, recusada ou nunca. Só lê arquivos, é rápido."""
    guardado = ler(CONFERIDO) if guardado is None else guardado
    aqui, nova = ler(INSTALADA), guardado.get("versao", {})
    estado = "nunca"
    if guardado.get("problema"):
        estado = "recusada"
    elif nova.get("numero", 0) > aqui.get("numero", 0) and ler(FALHOU).get("para") != nova["numero"]:
        estado = "nova"
    elif sistema_falta():
        estado = "falta-senha"
    elif nova.get("numero", 0) > aqui.get("numero", 0):
        estado = "falhou"
    elif nova:
        estado = "em-dia"
    return {"estado": estado, "aqui": aqui, "nova": nova, "problema": guardado.get("problema"), "quando": guardado.get("quando", 0)}


def bolinha(estado):
    """O aviso na tela some; o ponto no botão da central fica até a pessoa resolver. A barra troca o desenho sozinha quando o atalho muda."""
    try:
        with open(BOTAO, encoding="utf-8") as arq:
            antes = arq.read()
        agora = re.sub(r"(?m)^(Icon=.*/central)(-nova)?\.svg$", r"\1%s.svg" % ("-nova" if estado in PRECISA_DELA else ""), antes)
        if agora != antes:
            gravar(BOTAO, agora)
    except OSError:  # a pessoa tirou o botão da barra
        pass


# ---------- pacote ----------
def extrair(pacote, destino):
    """Só arquivos comuns, dentro da pasta, e nada enorme."""
    with zipfile.ZipFile(io.BytesIO(pacote)) as arq:
        partes = arq.infolist()
        if len(partes) > 500 or sum(p.file_size for p in partes) > 4 * LIMITE:
            raise Recusado("O pacote é grande demais. Não instalei.")
        for parte in partes:
            nome = parte.filename
            modo = parte.external_attr >> 16
            if nome.startswith("/") or "\\" in nome or ".." in nome.split("/") or (modo & 0o170000) not in (0, 0o100000, 0o040000):
                raise Recusado("O pacote tem um arquivo estranho. Não instalei.")
            alvo = os.path.join(destino, nome)
            if parte.is_dir():
                os.makedirs(alvo, exist_ok=True)
                continue
            os.makedirs(os.path.dirname(alvo), exist_ok=True)
            with open(alvo, "wb") as saida:
                saida.write(arq.read(parte))
            os.chmod(alvo, 0o755 if modo & 0o100 else 0o644)


def provar(pasta):
    """A versão nova abre? Testa antes de trocar."""
    for raiz, _, nomes in os.walk(pasta):
        for nome in nomes:
            caminho = os.path.join(raiz, nome)
            if nome.endswith(".py"):
                with open(caminho, encoding="utf-8") as arq:
                    ast.parse(arq.read())
            elif nome.endswith(".sh"):
                subprocess.run(["bash", "-n", caminho], check=True, capture_output=True)
            elif nome.endswith(".json"):
                with open(caminho, encoding="utf-8") as arq:
                    json.load(arq)
    subprocess.run([sys.executable, pasta + "/central-rapida.py", "--provar"], check=True, capture_output=True, timeout=120)


def preparar(versao, bruto, assinatura, pacote):
    """Deixa a versão nova pronta em versoes/N, sem tocar na que está em uso."""
    if hashlib.sha256(pacote).hexdigest() != versao["sha256"]:
        raise Recusado("O arquivo chegou diferente do que foi publicado. Não instalei. Tente de novo.")
    final = "%s/%d" % (VERSOES, versao["numero"])
    pasta = tempfile.mkdtemp(prefix=".nova-", dir=VERSOES)
    try:
        extrair(pacote, pasta)
        provar(pasta)
        os.makedirs(pasta + "/.pacote")
        for nome, dados in (("kit.zip", pacote), ("versao.json", bruto), ("versao.json.sig", assinatura)):
            gravar(pasta + "/.pacote/" + nome, dados)
        os.chmod(pasta, 0o755)
        if os.path.exists(final):  # sobra de uma tentativa que não deu certo
            os.replace(final, pasta + "/.sobra")
            shutil.rmtree(pasta + "/.sobra")
        os.replace(pasta, final)
    except BaseException:
        shutil.rmtree(pasta, ignore_errors=True)  # só a pasta de trabalho criada aqui em cima
        raise
    os.sync()  # sem bateria, a luz pode acabar a qualquer hora


# ---------- troca ----------
def montar(numero, de):
    feito = subprocess.run(["bash", "%s/%d/montar-visual.sh" % (VERSOES, numero), "--atualizar", str(de)],
                           stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=300)
    if feito.returncode:
        anotar("montar %d falhou: %s" % (numero, feito.stdout.strip().splitlines()[-1:] or "sem mensagem"))
    elif numero < 6:
        time.sleep(6.5)  # a montagem da 5 não espera o Xfce gravar os ajustes no disco, que leva até 5 s
    return feito.returncode == 0


def fim_da_troca(guardar_como):
    os.replace(NO_MEIO, guardar_como)
    with contextlib.suppress(FileNotFoundError):
        os.remove(AO_ENTRAR)


def trocar(para, extra=None):
    """Troca de versão. Se não der certo, monta de novo a que estava."""
    if shutil.disk_usage(PASTA).free < 50e6:  # acabar o espaço no meio misturaria as duas versões
        raise OSError(errno.ENOSPC, "HD cheio")
    de = ler(INSTALADA)
    # se a luz acabar agora, na próxima entrada a versão que funcionava é montada de novo, com o programa dela
    gravar(AO_ENTRAR, "[Desktop Entry]\nType=Application\nName=Terminar atualização do kit\nNoDisplay=true\n"
           'Exec=/usr/bin/python3 "%s/%d/atualizar.py" --retomar --ao-entrar\n' % (VERSOES, de.get("numero", 0)))
    gravar(NO_MEIO, {"de": de.get("numero", 0), "para": para})
    os.sync()
    diz("Montando...")
    if not montar(para, de.get("numero", 0)):
        diz("Não deu certo. Voltando para a versão de antes...")
        if montar(de.get("numero", 0), para):
            gravar(INSTALADA, de)
        fim_da_troca(FALHOU)
        diz("A versão nova não funcionou aqui. Voltei para a de antes, está tudo no lugar.")
        return 2
    novo = ler("%s/%d/versao.json" % (VERSOES, para))
    novo.update(extra if extra is not None else {"anterior": de.get("numero", 0)})
    gravar(INSTALADA, novo)
    os.sync()
    fim_da_troca(VERSOES + "/ultima-troca.json")
    if ler(FALHOU).get("para") == para:  # falhou uma vez, mas agora deu certo
        os.remove(FALHOU)
    anotar("versão %d -> %d" % (de.get("numero", 0), para))
    return 0


def instalar():
    with trava():
        diz("Baixando...")
        versao, bruto, assinatura = buscar()
        gravar(CONFERIDO, {"quando": time.time(), "versao": versao})
        if versao["numero"] <= instalada():
            diz("Já está na versão mais nova.")
            return 0
        pacote = baixar(versao["arquivo"])
        diz("Conferindo...")
        try:
            preparar(versao, bruto, assinatura, pacote)
        except (SyntaxError, ValueError, subprocess.SubprocessError, zipfile.BadZipFile) as erro:
            anotar("versão %d não passou no teste: %s" % (versao["numero"], type(erro).__name__))
            raise Recusado("A versão nova não passou no teste. Não instalei, está tudo como antes.") from None
        volta = trocar(versao["numero"])
        if not volta:
            diz("Pronto. Falta a senha para terminar a parte do sistema." if sistema_falta() else "Pronto!")
        return volta


def anterior():
    """Número da versão para onde dá para voltar, ou 0."""
    numero = ler(INSTALADA).get("anterior", 0)
    return numero if numero and os.path.exists("%s/%d/montar-visual.sh" % (VERSOES, numero)) else 0


def voltar():
    with trava():
        numero = anterior()
        if not numero:
            raise Recusado("Não há versão guardada para voltar.")
        volta = trocar(numero, {})
        if not volta:
            diz("Pronto, voltou para a versão %d." % numero)
        return volta


def retomar():
    """A luz acabou no meio da troca: monta de novo a versão que estava funcionando."""
    if not os.path.exists(NO_MEIO):
        with contextlib.suppress(FileNotFoundError):
            os.remove(AO_ENTRAR)
        return 0
    if "--ao-entrar" in sys.argv:
        time.sleep(8)  # deixa a barra terminar de abrir
    with trava():
        meio, aqui = ler(NO_MEIO), ler(INSTALADA)
        diz("A última atualização foi cortada no meio. Arrumando...")
        certo = montar(aqui.get("numero", 0), meio.get("para", 0))
        anotar("troca %s -> %s cortada; montei %s de novo" % (meio.get("de"), meio.get("para"), aqui.get("numero")))
        fim_da_troca(VERSOES + "/ultimo-corte.json")
        diz("Pronto!" if certo else "Não consegui arrumar sozinho. Peça ajuda.")
        return 0 if certo else 2


# ---------- parte do sistema ----------
def marca_da_parte(pacote, parte):
    """Um número que muda se qualquer arquivo da parte mudar. O kit-sistema faz a mesma conta em marca_da_pasta."""
    conta = hashlib.sha256()
    for nome in sorted(n[len(parte) + 1:] for n in pacote.namelist() if n.startswith(parte + "/") and not n.endswith("/")):
        conta.update(("%s\0%s\0" % (nome, hashlib.sha256(pacote.read(parte + "/" + nome)).hexdigest())).encode())
    return conta.hexdigest()


def sistema_falta():
    """Partes do sistema que esta versão mudou e que ainda esperam a senha."""
    feito = ler(FEITO_NO_SISTEMA)
    try:
        with zipfile.ZipFile("%s/%d/.pacote/kit.zip" % (VERSOES, instalada())) as pacote:
            return [parte for parte, sinal in PARTES.items()
                    if parte in feito and os.path.exists(sinal) and feito[parte] != marca_da_parte(pacote, parte)]
    except (OSError, zipfile.BadZipFile):
        return []


# ---------- relatório para quem for ajudar ----------
def relatorio():
    """Só o que serve para achar defeito. Não inclui nome de rede, sites, senhas nem arquivos da pessoa."""
    def saida(*comando):
        try:
            return subprocess.run(comando, capture_output=True, text=True, timeout=20, env=dict(os.environ, LC_ALL="C")).stdout.strip()
        except (OSError, subprocess.SubprocessError):
            return "não consegui ver"

    def conteudo(caminho):
        try:
            with open(caminho) as arq:
                return arq.read().strip()
        except OSError:
            return "não existe"

    temperaturas = []
    for base in sorted(os.listdir("/sys/class/thermal")) if os.path.isdir("/sys/class/thermal") else []:
        valor = conteudo("/sys/class/thermal/%s/temp" % base)
        if valor.lstrip("-").isdigit():
            temperaturas.append("%s %d graus" % (conteudo("/sys/class/thermal/%s/type" % base), int(valor) // 1000))
    memoria = "\n".join(linha for linha in conteudo("/proc/meminfo").splitlines()
                        if linha.split(":")[0] in ("MemTotal", "MemAvailable", "SwapTotal", "SwapFree", "Zswap", "Zswapped"))
    partes = (
        ("Kit", "versão %s, última conferida %s\nparte do sistema esperando senha: %s\n%s" % (
            instalada(), ler(CONFERIDO).get("versao", {}).get("numero", "nenhuma"), ", ".join(sistema_falta()) or "nenhuma",
            "\n".join(conteudo(REGISTRO).splitlines()[-10:]))),
        ("Programas do kit que deram erro", "\n".join(conteudo(PASTA + "/erros.txt").splitlines()[-12:]) if os.path.exists(PASTA + "/erros.txt") else "nenhum"),
        ("Escolhas da pessoa", conteudo(os.path.expanduser("~/.config/kit-visual.json"))),
        ("Sistema", "%s\n%s\nligado há %s\n%s" % (
            next((linha for linha in conteudo("/etc/os-release").splitlines() if linha.startswith("PRETTY_NAME")), ""),
            saida("uname", "-r"), saida("uptime", "-p").replace("up ", "", 1), saida("systemd-analyze", "time").split("\n")[0])),
        ("Tempo de ligar, em segundos", "%s%s" % (
            "ligar mais rápido saiu sozinho, porque não deu certo aqui\n" if os.path.exists("/var/lib/kit-ligar/voltou-sozinho") else "",
            "\n".join(conteudo("/var/lib/kit-medidas/resumo.txt").splitlines()[-12:]))),
        ("Memória", memoria + "\nzswap ligado: " + conteudo("/sys/module/zswap/parameters/enabled")),
        ("Espaço no HD", saida("df", "-h", "--output=target,size,used,avail,pcent", "/", "/home")),
        ("Temperatura", "\n".join(temperaturas) or "não consegui ver"),
        ("Processador", conteudo("/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor") + ", carga " + conteudo("/proc/loadavg")),
        ("Programas que mais usam memória", "\n".join(
            "%5d MB  %s" % (int(usa) // 1024, nome) for usa, nome in (
                linha.split(None, 1) for linha in saida("ps", "-eo", "rss=,comm=", "--sort=-rss").splitlines()[:10]))),
        ("Serviços com defeito", saida("systemctl", "--failed", "--no-legend", "--plain") or "nenhum"),
        ("Avisos de hardware desde que ligou", saida("journalctl", "-k", "-b", "-p", "3", "--no-pager", "-o", "cat", "-n", "25") or "nenhum"),
    )
    texto = "RELATÓRIO DO NOTEBOOK, %s\nPode mandar inteiro para quem for ajudar. Não tem senha, site nem arquivo seu.\n" % (
        datetime.datetime.now().strftime("%d/%m/%Y às %H:%M"))
    texto += "".join("\n== %s ==\n%s\n" % parte for parte in partes)
    mesa = saida("xdg-user-dir", "DESKTOP")
    mesa = mesa if os.path.isdir(mesa) else os.path.expanduser("~")
    caminho = mesa + "/Relatório do notebook.txt"
    gravar(caminho, texto)
    diz(caminho)
    return 0


# ---------- aviso na tela ----------
def aviso_na_tela(titulo, texto):
    """Clicar no aviso abre as Atualizações. Espera ele sumir e sai: nada fica na memória."""
    import gi
    gi.require_version("Gio", "2.0")
    from gi.repository import Gio, GLib
    quem, onde = "org.freedesktop.Notifications", "/org/freedesktop/Notifications"
    barra, laco, aviso = Gio.bus_get_sync(Gio.BusType.SESSION, None), GLib.MainLoop(), {}

    def chegou(_barra, _de, _onde, _quem, sinal, dados):
        if dados.unpack()[0] == aviso.get("numero") and sinal in ("ActionInvoked", "NotificationClosed") and laco.is_running():
            # clicar fora do botão só fecha o aviso, com o motivo 2 (fechado por ela). Para ela é o mesmo clique
            if sinal == "ActionInvoked" or dados.unpack()[1] == 2:
                subprocess.Popen([sys.executable, "-I", PASTA + "/ligeiro.py", PASTA + "/configuracoes.py", NOME], start_new_session=True)
            laco.quit()

    barra.signal_subscribe(quem, quem, None, onde, None, Gio.DBusSignalFlags.NONE, chegou)
    aviso["numero"], = barra.call_sync(quem, onde, quem, "Notify", GLib.Variant("(susssasa{sv}i)", (
        "Atualizações", 0, "system-software-update", titulo, texto, ["default", "Ver"], {}, 60000)),
        None, Gio.DBusCallFlags.NONE, 10000, None).unpack()
    GLib.timeout_add_seconds(120, laco.quit)
    laco.run()


def contar_que_atualizou():
    """Quem escolheu Atualizar e desligar não viu o fim: na primeira vez que entra depois, fica sabendo que deu certo."""
    troca, numero = ler(VERSOES + "/ultima-troca.json"), instalada()
    if troca.get("para") == numero > troca.get("de", 0) and ler(CONTADO).get("numero") != numero and not sistema_falta():
        gravar(CONTADO, {"numero": numero})
        aviso_na_tela("O notebook foi atualizado", "Deu tudo certo. Clique aqui para ver o que mudou.")


# ---------- página da central e da janela de Configurações ----------
def avisar(central, linha):
    """Mostra na linha da página inicial se há versão nova. Pergunta na internet no máximo uma vez por dia."""
    textos = {"nova": "●  Versão nova", "falta-senha": "●  Falta a senha", "recusada": "●  Veja o aviso",
              "falhou": "Veja o aviso", "em-dia": "Tudo em dia"}

    def mostrar(*_):
        estado = situacao()["estado"]
        bolinha(estado)
        linha.dica.set_text(textos.get(estado, DICA))
        estilo = linha.get_style_context()
        (estilo.add_class if estado in PRECISA_DELA else estilo.remove_class)("novidade")

    mostrar()
    if os.path.exists(NO_MEIO):
        central.nucleo.rodar([sys.executable, os.path.abspath(__file__), "--retomar"], mostrar)
    elif time.time() - ler(CONFERIDO).get("quando", 0) > HORAS * 3600:
        central.nucleo.rodar([sys.executable, os.path.abspath(__file__), "--conferir"], mostrar)


def atualizar_e_sair(central, saida):
    """"Atualizar e desligar", como no Windows. saida: --halt ou --reboot, do xfce4-session-logout."""
    central.paginas.set_visible_child_name("atualizar")
    central.atualizar_e_sair(saida)


def pagina(central, voltar=None):
    """voltar: a central é estreita e precisa de título e botão Voltar; a janela de Configurações já tem os dela."""
    import gi
    gi.require_version("Gtk", "3.0")
    from gi.repository import Gio, GLib, Gtk
    fora = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
    ocupado, depois, mostrado = {"sim": False}, {"saida": None}, {"estado": None}

    def frase(texto, classe):
        rotulo = Gtk.Label(label=texto, xalign=0, wrap=True, max_width_chars=1, hexpand=True)
        rotulo.get_style_context().add_class(classe)
        return rotulo

    if voltar:
        fora.pack_start(frase(NOME, "titulo"), False, False, 0)
    cartao, textos = Gtk.Box(spacing=14), Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, valign=Gtk.Align.CENTER)
    cartao.get_style_context().add_class("controles")
    titulo, detalhe = frase("", "titulo"), frase("", "dica")
    textos.pack_start(titulo, False, False, 0)
    textos.pack_start(detalhe, False, False, 0)
    cartao.pack_start(textos, True, True, 0)
    roda = Gtk.Spinner(no_show_all=True)
    cartao.pack_end(roda, False, False, 0)
    fora.pack_start(cartao, False, False, 0)
    novidades = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    fora.pack_start(novidades, False, False, 0)
    botoes = Gtk.Box(orientation=Gtk.Orientation.VERTICAL if voltar else Gtk.Orientation.HORIZONTAL, spacing=8 if voltar else 6)
    principal_ = central._botao("", lambda *_: agir())
    volta = central._botao("", lambda *_: rodar("--voltar") if mostrado["estado"] == "perguntando" else perguntar_volta())
    ajuda = central._botao("Fazer relatório para ajuda", lambda *_: fazer_relatorio())
    sair = central._botao("Voltar", lambda *_: voltar())
    if not voltar:  # a janela é larga: o botão que importa fica no cartão, ao lado do que ele resolve
        principal_.set_valign(Gtk.Align.CENTER)
        cartao.pack_end(principal_, False, False, 0)
    for peca in (principal_, volta, ajuda, sair) if voltar else (volta, ajuda):
        botoes.pack_start(peca, False, False, 0)
    fora.pack_start(botoes, False, False, 0)

    def lista(textos):
        for parte in novidades.get_children():
            parte.destroy()
        for texto in textos[:6]:
            linha, ponto = Gtk.Box(spacing=8), Gtk.Label(label="•", valign=Gtk.Align.START)
            ponto.get_style_context().add_class("dica")
            linha.pack_start(ponto, False, False, 0)
            linha.pack_start(frase(str(texto)[:160], "dica"), True, True, 0)
            novidades.pack_start(linha, False, False, 0)
        novidades.show_all()
        novidades.set_visible(bool(textos))

    def desenhar(estado=None, aviso=None):
        agora = situacao()
        nome = estado or agora["estado"]
        mostrado["estado"] = nome
        bolinha(agora["estado"])
        aqui, nova = agora["aqui"], agora["nova"]
        qual = "Versão %s, de %s." % (aqui.get("numero", "?"), aqui.get("data", "?"))
        botao = "Procurar de novo"
        lista([])
        if nome == "nova":
            titulo.set_text("Versão nova")
            detalhe.set_text("Versão %s, de %s. Leva cerca de um minuto." % (nova["numero"], nova.get("data", "?")))
            lista(nova.get("novidades", []))
            botao = "Atualizar agora"
        elif nome == "falhou":
            titulo.set_text("Versão %s não deu certo" % nova["numero"])
            detalhe.set_text("Ela não funcionou neste notebook, e a de antes continua no lugar. Avise quem cuida dele.")
            botao = "Tentar de novo"
        elif nome == "falta-senha":
            titulo.set_text("Falta a sua senha")
            detalhe.set_text("Para terminar: " + ", ".join(NOMES[p] for p in sistema_falta()) + ".")
            botao = "Terminar"
        elif nome == "recusada":
            titulo.set_text("Não instalei")
            detalhe.set_text(agora["problema"] or "")
        elif nome == "sem-internet":
            titulo.set_text("Sem internet")
            detalhe.set_text("Não consegui procurar agora. " + qual)
        elif nome == "nunca":
            titulo.set_text("Procurar versão nova")
            detalhe.set_text(qual)
            botao = "Procurar agora"
        else:
            titulo.set_text("Tudo em dia")
            detalhe.set_text(qual)
            lista(aqui.get("novidades", []))
        if aviso:
            detalhe.set_text(aviso)
        principal_.set_label(botao)
        estilo = principal_.get_style_context()
        (estilo.add_class if nome in ("nova", "falta-senha") else estilo.remove_class)("principal")
        volta.set_label("Voltar para a versão de antes")
        volta.set_visible(bool(anterior()) and nome != "nova")
        ajuda.set_visible(True)
        sair.set_visible(True)
        central.posicionar()

    def perguntar_volta():
        mostrado["estado"] = "perguntando"
        titulo.set_text("Voltar para a versão %d?" % anterior())
        detalhe.set_text("O que chegou nesta versão sai. As suas cores, fotos e arquivos ficam como estão.")
        lista([])
        principal_.set_label("Não, deixar como está")
        volta.set_label("Sim, voltar")
        volta.set_sensitive(False)  # quem clicou duas vezes sem querer não responde sim
        GLib.timeout_add(800, lambda: volta.set_sensitive(True))
        ajuda.set_visible(False)
        sair.set_visible(False)  # dois "voltar" na mesma pergunta confundem
        central.posicionar()

    def livre(sim):
        ocupado["sim"] = not sim
        for peca in (principal_, volta, ajuda, sair):
            peca.set_visible(sim)
        roda.set_property("active", not sim)
        roda.set_visible(not sim)
        if sim:
            central._soltar()
            for demora in (1000, 3000, 6000):  # a barra demora a ocupar o lugar dela depois de uma troca
                GLib.timeout_add(demora, central.posicionar)
        else:
            central.segurar = True  # não fecha no meio

    def agir():
        nome = mostrado["estado"]  # faz o que está escrito no botão, mesmo se a resposta mudou enquanto a página estava aberta
        if nome in ("nova", "falhou"):
            rodar("--instalar")
        elif nome == "falta-senha":
            pedir_senha()
        elif nome == "perguntando":
            desenhar()
        else:
            livre(False)
            titulo.set_text("Procurando...")

            def respondeu(certo, texto):
                livre(True)
                desenhar(texto if texto == "sem-internet" else None if certo else "nunca", None if certo else texto)

            central.nucleo.rodar([sys.executable, os.path.abspath(__file__), "--conferir", "--agora"], respondeu)

    def comecar_e_sair(saida):
        depois["saida"] = saida
        mostrado["estado"] = situacao()["estado"]
        (agir if situacao()["estado"] in ("nova", "falta-senha") else acabou)()  # se não há mais o que atualizar, só sai

    central.atualizar_e_sair = comecar_e_sair

    def acabou(aviso=None):
        livre(True)
        saida, depois["saida"] = depois["saida"], None
        if saida:  # a pessoa pediu para desligar ou reiniciar no fim
            central.esconder()
            central.nucleo.abrir(["xfce4-session-logout", saida])
        else:
            desenhar(aviso=aviso)

    def pedir_senha():
        livre(False)
        titulo.set_text("Esperando a senha...")
        detalhe.set_text("Digite na janela que vai abrir.")
        pacote = "%s/%d/.pacote" % (VERSOES, instalada())

        def pronto(certo, texto):
            if not certo:  # vai no relatório: sem isto, ninguém descobre o que parou
                anotar("parte do sistema não terminou: %s" % (" / ".join(texto.splitlines()[-4:]) or "sem senha ou sem resposta"))
            acabou(None if certo else "Não terminou. A versão nova já funciona; dá para terminar depois.")

        central.nucleo.rodar(["pkexec", SISTEMA, pacote], pronto)

    def rodar(acao):
        """Mostra cada passo enquanto o outro processo trabalha."""
        livre(False)
        lista([])
        titulo.set_text("Atualizando..." if acao == "--instalar" else "Voltando...")
        cuidado = {"--halt": "Ele pode pedir a sua senha. No fim, desliga sozinho.",
                   "--reboot": "Ele pode pedir a sua senha. No fim, reinicia sozinho."}.get(depois["saida"], "Não desligue o notebook.")
        detalhe.set_text(cuidado)
        processo = Gio.Subprocess.new([sys.executable, os.path.abspath(__file__), acao],
                                      Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_SILENCE)
        leitor, ultima = Gio.DataInputStream.new(processo.get_stdout_pipe()), {"texto": ""}

        def chegou(_, resultado):
            texto, _tamanho = leitor.read_line_finish_utf8(resultado)
            if texto is None:
                processo.wait_async(None, terminou)
                return
            ultima["texto"] = texto
            detalhe.set_text(texto + " " + cuidado if texto.endswith("...") else texto)
            central.posicionar()
            leitor.read_line_async(GLib.PRIORITY_DEFAULT, None, chegou)

        def terminou(_, resultado):
            processo.wait_finish(resultado)
            certo = processo.get_if_exited() and processo.get_exit_status() == 0
            central.velha = central.velha or certo  # ao fechar, sai da memória: a próxima abertura já é a versão nova
            if certo and sistema_falta() and depois["saida"]:
                pedir_senha()
            elif certo and acao == "--voltar":  # sem isto a página só ofereceria a versão nova, como se nada tivesse acontecido
                acabou("Pronto! Voltou para a versão %d. Não precisa fazer mais nada." % instalada())
                titulo.set_text("Versão de antes")
            elif certo:
                if not sistema_falta():  # ela está vendo: não precisa do aviso da próxima vez
                    gravar(CONTADO, {"numero": instalada()})
                acabou(None if sistema_falta() else "Pronto! Agora é a versão %d. Não precisa fazer mais nada." % instalada())
            else:
                acabou(ultima["texto"] or "Não deu certo. Está tudo como antes.")

        leitor.read_line_async(GLib.PRIORITY_DEFAULT, None, chegou)

    def fazer_relatorio():
        livre(False)

        def pronto(certo, texto):
            livre(True)
            if certo and texto:
                central.esconder()
                GLib.timeout_add(250, lambda: central.nucleo.abrir(["xdg-open", texto.splitlines()[-1]]) and False)
            else:
                detalhe.set_text("Não consegui fazer o relatório.")

        central.nucleo.rodar([sys.executable, os.path.abspath(__file__), "--relatorio"], pronto)

    fora.connect("map", lambda *_: ocupado["sim"] or desenhar())
    return fora


def principal():
    acao = sys.argv[1] if len(sys.argv) > 1 else ""
    try:
        if acao == "--conferir":
            avisa = "--avisar" in sys.argv
            if avisa:
                with contextlib.suppress(Exception):
                    contar_que_atualizou()
            agora = conferir("--agora" in sys.argv)
            for espera in (180, 600) if "--insistir" in sys.argv else ():  # ao ligar, o Wi-Fi às vezes demora
                if agora["estado"] != "sem-internet":
                    break
                time.sleep(espera)
                agora = conferir(True)
            print(agora["estado"])
            estado = situacao()["estado"]  # sem internet, continua valendo o que já se sabia
            bolinha(estado)
            with contextlib.suppress(Exception):  # sem quem mostre avisos, o ponto no botão da central continua dizendo
                if avisa and agora["estado"] == "nova":
                    aviso_na_tela("Tem novidade para o notebook", "Clique aqui para ver. Ou, quando for desligar, escolha Atualizar e desligar.")
                elif avisa and estado == "falta-senha":
                    aviso_na_tela("Falta a sua senha", "É para terminar a atualização. Clique aqui.")
            return 0
        acoes = {"--instalar": instalar, "--voltar": voltar, "--retomar": retomar, "--relatorio": relatorio}
        if acao not in acoes:
            print(__doc__)
            return 1
        return acoes[acao]()
    except Recusado as erro:
        diz(str(erro))
        return 3
    except urllib.error.HTTPError:
        diz("O lugar das atualizações não respondeu direito. Tente de novo mais tarde.")
        return 4
    except (urllib.error.URLError, TimeoutError):
        diz("Sem internet. Tente de novo mais tarde.")
        return 4
    except OSError as erro:
        diz("O HD está cheio. Apague vídeos que não usa mais, esvazie a lixeira e tente de novo." if erro.errno == errno.ENOSPC
            else "Não deu certo: %s. Está tudo como antes." % (erro.strerror or "erro no disco"))
        return 4


if __name__ == "__main__":
    sys.exit(principal())
