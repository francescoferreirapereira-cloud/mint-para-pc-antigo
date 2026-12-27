#!/usr/bin/env python3
"""As conferências da página "Segurança" das Configurações: diz se está tudo protegido e o que fazer se não estiver.

Só lê o que qualquer pessoa pode ler e só confere quando a página abre: nada fica rodando.
Senha, só se a pessoa clicar para ligar algo que esteja desligado. Quem desenha a página é o configuracoes.py.
  python3 seguranca.py    mostra a mesma lista no terminal; termina com erro se houver aviso
"""
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import time

UBLOCK = "uBlock0@raymondhill.net"
AUTOMATICA = ("/var/lib/linuxmint/mintupdate-automatic-upgrades-enabled",  # o Mint cria os dois ao ligar
              "/etc/systemd/system/timers.target.wants/mintupdate-automation-upgrade.timer")
OPCOES = "/etc/mintupdate-automatic-upgrades.conf"
PENDRIVE = ["xfconf-query", "-c", "thunar-volman", "-p", "/autorun/enabled"]
PENDENTES = ["nice", "-n", "19", "mintupdate-cli", "list"]
ATUALIZADOR = ["mintupdate"]
# o sistema já lê a saúde dos discos a cada 10 minutos: aqui só se pergunta a ele
DISCOS = ["gdbus", "call", "--system", "--timeout", "8", "--dest", "org.freedesktop.UDisks2", "--object-path", "/org/freedesktop/UDisks2",
          "--method", "org.freedesktop.DBus.ObjectManager.GetManagedObjects"]
UFW = ["pkexec", "/usr/sbin/ufw"]
LIGAR_AUTOMATICA = ["pkexec", "/usr/bin/mintupdate-automation", "upgrade", "enable"]  # o mesmo que o Mint usa por dentro
DIAS_DA_COPIA = 60


def ler(caminho):
    try:
        with open(caminho, encoding="utf-8", errors="replace") as arq:
            return arq.read()
    except OSError:
        return ""


def ler_json(caminho):
    try:
        dados = json.loads(ler(caminho))
    except ValueError:
        return {}
    return dados if isinstance(dados, dict) else {}


# Cada conferência devolve: está bom?, frase curta e, se dá para resolver, o nome do botão e o comando dele.
def firewall():
    if not re.search(r"^ENABLED=yes", ler("/etc/ufw/ufw.conf"), re.M):
        return False, "Desligada. Alguém de fora pode tentar entrar.", "Ligar", UFW + ["enable"]
    if not re.search(r'^DEFAULT_INPUT_POLICY="(DROP|REJECT)"', ler("/etc/default/ufw"), re.M):
        return False, "Ligada, mas deixa gente de fora entrar.", "Fechar", UFW + ["default", "deny", "incoming"]
    return True, "Ligada. Barra quem tenta entrar de fora."


def automatica():
    if all(map(os.path.lexists, AUTOMATICA)):
        return True, "Ligadas. Entram sem você precisar fazer nada."
    return False, "Desligadas. Sem elas o notebook fica desprotegido com o tempo.", "Ligar", LIGAR_AUTOMATICA


def pendentes(texto):
    """texto: saída de "mintupdate-cli list", uma atualização por linha, com o tipo na frente."""
    tipos = [linha.split()[0] for linha in texto.splitlines() if len(linha.split()) >= 3]
    importantes = tipos.count("security") + tipos.count("kernel")
    if automatica()[0]:  # o que entra sozinho não é problema dela; com --only-security o kernel fica de fora
        importantes = tipos.count("kernel") if "--only-security" in ler(OPCOES) else 0
    if importantes:
        return False, "%d importante%s esperando." % (importantes, "s" * (importantes > 1)), "Abrir", ATUALIZADOR
    return True, "%d esperando, sem pressa." % len(tipos) if tipos else "Nada esperando, tudo em dia."


def navegador():
    if UBLOCK not in ler("/etc/firefox/policies/policies.json"):
        return False, "Sem proteção contra anúncio e site perigoso. Avise quem cuida do notebook."
    casa = os.path.expanduser("~")
    for pasta in ("/.config/mozilla/firefox/", "/.mozilla/firefox/"):  # lugar novo e lugar antigo
        for caminho in glob.glob(casa + pasta + "*/extensions.json"):
            for extra in ler_json(caminho).get("addons", []):
                if extra.get("id") == UBLOCK and extra.get("active"):
                    return True, "Bloqueia anúncio e site perigoso."
    return False, "A proteção entra sozinha: abra o Firefox uma vez, com internet, e espere um minuto.", "Abrir", ["firefox"]


def programas():
    if ler("/sys/module/apparmor/parameters/enabled").startswith("Y"):
        return True, "Ligada. Um programa não mexe no que é dos outros."
    return False, "Desligada. Avise quem cuida do notebook."


def restauracao():
    fazer = ["timeshift-launcher"]
    try:
        copias = sorted(p for p in os.listdir("/timeshift/snapshots") if re.match(r"\d{4}-\d\d-\d\d_", p))
    except OSError:
        copias = []
    if copias:
        dia = time.strptime(copias[-1][:10], "%Y-%m-%d")
        quando = time.strftime("%d/%m/%Y", dia)
        if time.time() - time.mktime(dia) < DIAS_DA_COPIA * 86400:
            return True, "A última é de %s." % quando
        return False, "A última é de %s. Vale fazer outra." % quando, "Fazer", fazer
    if ler_json("/etc/timeshift/timeshift.json").get("snapshot_count", "0") not in ("", "0"):  # guardada em outro disco
        return True, "Já existe uma cópia."
    return False, "Nenhuma ainda. Serve para voltar atrás se algo quebrar.", "Fazer", fazer


def pendrive(texto):
    if texto == "true":
        return False, "Abre programa sozinho ao colocar, e isso é perigoso.", "Desligar", PENDRIVE + ["-s", "false"]
    return True, "Não abre programa sozinho."


def disco(texto):
    """texto: tudo o que o UDisks2 sabe. De disco que não se examina sozinho só se diz o espaço."""
    if "'SmartFailing': <true>" in texto:
        return False, "Está falhando. Copie hoje os seus arquivos para um pendrive e avise quem cuida do notebook.", "Copiar", ["thunar"]
    livre = shutil.disk_usage(os.path.expanduser("~")).free / 1e9
    if livre < 5:
        return False, "Quase cheio. Apague vídeos que não usa mais e esvazie a lixeira.", "Lixeira", ["thunar", "trash:///"]
    saude = ""
    if re.search(r"'SmartNumBadSectors': <int64 [1-9]", texto):
        saude = "Funcionando, mas já tem partes gastas. Guarde cópia dos seus trabalhos. "
    elif "'SmartFailing': <false>" in texto and re.search(r"'SmartUpdated': <uint64 [1-9]", texto):
        saude = "Nenhum sinal de defeito. "
    return True, saude + "Cabem mais %d GB." % livre


def de_longe():
    """Só aparece quando está ligado: num notebook de estudo não faz falta."""
    if glob.glob("/etc/systemd/system/*.wants/ssh*.s*") + glob.glob("/etc/systemd/system/*.requires/ssh*.s*"):
        return False, "Outra pessoa pode usar este notebook de longe. Se não foi você que pediu, avise quem cuida dele."
    return None


# nome na página, conferência, comando que ela precisa rodar antes (ou None)
ITENS = (
    ("Proteção contra invasão", firewall, None),
    ("Correções de segurança", automatica, None),
    ("Atualizações do sistema", pendentes, PENDENTES),
    ("Proteção do Firefox", navegador, None),
    ("Proteção entre os programas", programas, None),
    ("Cópia do sistema", restauracao, None),
    ("HD do notebook", disco, DISCOS),
    ("Pendrive", pendrive, PENDRIVE),
    ("Acesso de longe", de_longe, None),
)


def existe(comando):
    return shutil.which("mintupdate-cli" if comando is PENDENTES else comando[0])


def principal():
    avisos = 0
    for nome, funcao, comando in ITENS:
        if comando:
            if not existe(comando):
                continue
            feito = subprocess.run(comando, capture_output=True, text=True, env=dict(os.environ, LC_ALL="C"))
            achado = funcao(feito.stdout.strip()) if not feito.returncode or comando is not PENDENTES else None
        else:
            achado = funcao()
        if achado:
            avisos += not achado[0]
            print("%-6s %-25s %s" % ("ok" if achado[0] else "AVISO", nome, achado[1]))
    print("Tudo certo." if not avisos else "1 aviso." if avisos == 1 else "%d avisos." % avisos)
    return 1 if avisos else 0


if __name__ == "__main__":
    sys.exit(principal())
