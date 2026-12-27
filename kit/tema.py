"""Pinta as janelas dos programas: copia o tema do Mint e puxa os cinzas dele para a cor escolhida.

Só troca cor, com a mesma claridade, então a letra continua legível e o resto do tema fica igual. Os desenhos
(assets) são atalhos para os do Mint. O tema pronto fica em ~/.themes/Kit-...; nada disto roda depois de pronto.
"""
import colorsys
import glob
import os
import re
import shutil
import struct
import tempfile
import zlib

TEMAS = os.path.expanduser("~/.themes")
VERSAO = "1"  # mude se a conta das cores mudar: os temas prontos são refeitos
CORES = re.compile(r"#([0-9a-fA-F]{6})\b|(rgba?)\((\d+), (\d+), (\d+)")


def pintor(cor, claro):
    """Devolve a função que troca um cinza do fundo das janelas pelo mesmo tom na cor escolhida."""
    matiz, _, forca = colorsys.rgb_to_hls(*[int(cor[i:i + 2], 16) / 255 for i in (1, 3, 5)])
    prontas = {}

    def trocar(rgb):
        if rgb not in prontas:
            luz = (max(rgb) + min(rgb)) / 510
            nova = rgb
            if max(rgb) - min(rgb) <= 14 and (0.86 < luz < 1 if claro else 0.05 < luz < 0.40):
                forte = min(1, forca / 0.6) * (0.55 if claro else 0.40)
                nova = tuple(round(255 * canal) for canal in colorsys.hls_to_rgb(matiz, luz, forte))
            prontas[rgb] = nova
        return prontas[rgb]

    return trocar


def pintar_texto(texto, trocar):
    def cada(achou):
        if achou[1]:
            return "#%02x%02x%02x" % trocar(tuple(int(achou[1][i:i + 2], 16) for i in (0, 2, 4)))
        return "%s(%d, %d, %d" % (achou[2], *trocar((int(achou[3]), int(achou[4]), int(achou[5]))))

    return CORES.sub(cada, texto)


def repintar_pontos(imagem, linha, passo, trocar):
    """Desfaz o filtro de cada linha do PNG, troca a cor de cada ponto e guarda sem filtro."""
    bruto, antes, nova = zlib.decompress(imagem), bytes(linha), bytearray()
    for inicio in range(0, len(bruto), linha + 1):
        filtro, atual = bruto[inicio], bytearray(bruto[inicio + 1:inicio + 1 + linha])
        for x in range(linha):
            esquerda, cima, canto = (atual[x - passo], antes[x], antes[x - passo]) if x >= passo else (0, antes[x], 0)
            soma = (0, esquerda, cima, (esquerda + cima) // 2,
                    min((esquerda, cima, canto), key=lambda v: abs(esquerda + cima - canto - v)))[filtro]
            atual[x] = (atual[x] + soma) & 255
        antes = bytes(atual)
        nova.append(0)
        for x in range(0, linha, passo):
            nova += bytes(trocar(tuple(antes[x:x + 3]))) + antes[x + 3:x + passo]
    return zlib.compress(bytes(nova))


def pintar_png(origem, destino, trocar):
    """Bordas e botões das janelas. Não usa o GTK porque ele liga um programa separado para abrir cada imagem, e são 60."""
    with open(origem, "rb") as arq:
        dados = arq.read()
    largura, _, bits, tipo, _, _, trancada = struct.unpack(">IIBBBBB", dados[16:29])
    pontos, partes, lugar = b"", [], 8
    while lugar < len(dados):
        tamanho, nome = struct.unpack(">I4s", dados[lugar:lugar + 8])
        corpo = dados[lugar + 8:lugar + 8 + tamanho]
        lugar += 12 + tamanho
        if nome == b"PLTE":
            corpo = b"".join(bytes(trocar(tuple(corpo[n:n + 3]))) for n in range(0, tamanho, 3))
        if nome == b"IDAT" and tipo in (2, 6) and bits == 8 and not trancada:
            pontos += corpo
            continue
        if nome == b"IEND" and pontos:
            passo = 4 if tipo == 6 else 3
            partes.append((b"IDAT", repintar_pontos(pontos, largura * passo, passo, trocar)))
        partes.append((nome, corpo))
    with open(destino, "wb") as arq:
        arq.write(dados[:8] + b"".join(
            struct.pack(">I", len(corpo)) + nome + corpo + struct.pack(">I", zlib.crc32(nome + corpo)) for nome, corpo in partes))


def montar(base, cor, claro):
    """base: nome de um tema Mint-Y do sistema. Devolve o nome do tema pintado, ou o próprio base se não der."""
    de = "/usr/share/themes/" + base
    if not os.path.isdir(de):
        return base
    nome = "Kit-%s-%s" % ("claro" if claro else "escuro", cor[1:].lower())
    pronto = "%s/%s" % (TEMAS, nome)
    marca = "%s %s %d" % (VERSAO, base, os.stat(de).st_mtime)  # tema atualizado pelo Mint: pinta de novo
    try:
        with open(pronto + "/kit") as arq:
            if arq.read() == marca:
                return nome
    except OSError:
        pass
    os.makedirs(TEMAS, exist_ok=True)
    pasta, trocar = tempfile.mkdtemp(prefix=".kit-", dir=TEMAS), pintor(cor, claro)
    try:
        for parte in sorted(os.listdir(de)):
            if not os.path.isdir(de + "/" + parte) or parte == "cinnamon":
                continue
            os.makedirs("%s/%s" % (pasta, parte))
            for arquivo in os.listdir(de + "/" + parte):
                origem, destino = "%s/%s/%s" % (de, parte, arquivo), "%s/%s/%s" % (pasta, parte, arquivo)
                if arquivo.endswith(".css"):
                    with open(origem, encoding="utf-8") as arq:
                        texto = arq.read()
                    with open(destino, "w", encoding="utf-8") as arq:
                        arq.write(pintar_texto(texto, trocar))
                elif parte == "xfwm4" and arquivo.endswith(".png"):
                    pintar_png(origem, destino, trocar)
                else:
                    os.symlink(origem, destino)
        with open(pasta + "/index.theme", "w") as arq:
            arq.write("[Desktop Entry]\nType=X-GNOME-Metatheme\nName=%s\nEncoding=UTF-8\n" % nome)
        with open(pasta + "/kit", "w") as arq:
            arq.write(marca)
        os.chmod(pasta, 0o755)
        if os.path.exists(pronto):
            shutil.rmtree(pronto)  # só o tema que este programa fez
        os.replace(pasta, pronto)
        for velho in sorted(glob.glob(TEMAS + "/Kit-*"), key=os.path.getmtime)[:-4]:  # guarda só os últimos
            shutil.rmtree(velho, ignore_errors=True)
        return nome
    except (OSError, ValueError, IndexError, struct.error, zlib.error):
        shutil.rmtree(pasta, ignore_errors=True)
        return base
