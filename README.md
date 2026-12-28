# Mint para PC antigo

Um kit gratuito que deixa o Linux Mint Xfce bonito, leve e fácil para quem veio do Windows, mesmo num computador velho.

![Área de trabalho com o menu aberto](fotos/menu.jpg)

Ele foi feito pensando num notebook de 2012, com 4 GB de memória e HD comum. Tudo é em português, sem palavra técnica na tela.

## O que ele faz

**Visual**
- Barra em cima e programas numa dock, ou tudo embaixo igual ao Windows. Você escolhe o lugar, o tamanho e a cor.
- Menu com busca, central rápida (Wi-Fi, som, brilho, luz noturna, desligar) e uma janela de Configurações com tudo num lugar só.
- Botão direito na área de trabalho para trocar o papel de parede.
- A cor pode sair sozinha da sua foto de fundo. Trocou e não gostou? Aparece o botão Desfazer.
- As teclas que você já conhece: Windows abre o menu, Windows + setas encaixa a janela, Print tira foto da tela, Windows + Shift + S recorta um pedaço.

**Dia a dia**
- YouTube, Word e PowerPoint da internet na dock. Se já estiverem abertos, o ícone volta para a mesma aba.
- Perdeu um arquivo? **Procurar arquivos**, no menu, olha nas pastas, nos pen drives e até na lixeira.
- LibreOffice salva direto nos formatos do Word, do Excel e do PowerPoint.
- Programa travou? Ctrl + Alt + Del mostra uma lista simples com o botão Fechar.
- Volume separado para cada programa.
- Tela de senha que entra sem Enter, com o teclado numérico já ligado.

**Desempenho**
- Ajustes de memória, disco e processador para computador com pouca memória e HD.
- Liga mais rápido: o kit aprende nas duas primeiras ligadas e melhora da terceira em diante.
- Quase nada fica ligado à toa: a central abre quando você chama e sai da memória quando fecha.

**Segurança**
- Firewall ligado e correções de segurança do Mint entrando sozinhas.
- Firefox com bloqueio de anúncio e de site perigoso.

## Fotos

| Central rápida | Configurações |
|---|---|
| ![Central rápida](fotos/central.jpg) | ![Janela de Configurações](fotos/configuracoes.jpg) |
| **Janelas claras** | **Tudo embaixo, como no Windows** |
| ![Configurações com janelas claras](fotos/janelas-claras.jpg) | ![Barra igual à do Windows](fotos/igual-ao-windows.jpg) |
| **Tela de bloqueio** | **Tela de senha** |
| ![Tela de bloqueio com a hora](fotos/bloqueio.jpg) | ![Tela de senha](fotos/senha.jpg) |

## Manual para quem usa

Vai dar o computador para alguém que nunca usou Linux? O **[manual](MANUAL.md)** explica o dia a dia sem palavra técnica, com fotos: abrir programas, Wi-Fi, trabalhos da escola, prints, atualizar e o que fazer quando algo trava. Para ler no celular ou imprimir, baixe o [PDF](manual.pdf).

## O que você precisa

- [Linux Mint 27 **Xfce**](https://www.linuxmint.com/download.php) já instalado. É a única versão em que o kit foi testado. Cinnamon e MATE não servem.
- Internet durante a instalação.
- Uma conta que possa instalar programas (a primeira conta criada no Mint pode).

Antes de começar, faça uma cópia dos seus arquivos importantes e crie um ponto de volta no programa **Timeshift**, que já vem no Mint.

## Como instalar

1. Nesta página, clique no botão verde **Code** e depois em **Download ZIP**.
2. Abra a pasta **Downloads**, clique com o botão direito no arquivo e escolha **Extrair aqui**.
3. Entre na pasta que apareceu, clique com o botão direito num espaço vazio e escolha **Abrir terminal aqui**.
4. Digite o comando abaixo e aperte Enter:

   ```bash
   bash instalar.sh
   ```

5. Digite a sua senha quando ele pedir. Ela não aparece enquanto você digita, é normal.
6. Quando aparecer **Pronto!**, reinicie o computador.

Guarde a pasta: ela serve para desfazer.

Se quiser só o visual, sem mexer em desempenho, tela de senha e segurança, use `bash instalar.sh --so-visual`.

## Como desfazer

Abra o terminal na mesma pasta e digite:

```bash
bash instalar.sh --desfazer
```

O kit guarda uma cópia do que havia antes e nunca apaga arquivos: o que sai vai para uma pasta separada. Os programas do Mint que ele instalou continuam no computador.

## Se algo der errado

- **Ficou sem barra:** aperte Ctrl + Alt + T e rode o `instalar.sh` de novo.
- **A tela de senha não abriu:** aperte Ctrl + Alt + F3, entre com usuário e senha e digite `sudo kit-tela-antiga`. A tela do Mint volta.
- **Outro problema:** na central, abra **Atualizações** e clique em **Fazer relatório para ajuda**. Leia o arquivo antes de mandar, e conte o que aconteceu na aba **Issues** desta página.

## Atualizações

Dois minutos depois de você entrar, o kit pergunta a este GitHub se há versão nova. Ele só avisa: nada é instalado sem você apertar **Atualizar agora**. Só entra versão assinada pelo dono do projeto, e dá para voltar para a de antes.

## Bom saber antes de instalar

- O Firefox ganha o [uBlock Origin](https://github.com/gorhill/uBlock) e passa a usar o [DNS da Cloudflare](https://developers.cloudflare.com/1.1.1.1/setup/) que barra sites perigosos. Isso quer dizer que os endereços dos sites que você abre são consultados na Cloudflare. Dá para trocar nas configurações do Firefox.
- O kit não coleta nada sobre você e não tem conta nem cadastro.
- Ele não mexe no GRUB, no fstab nem na BIOS. Só mexe na parte que liga o computador se você pedir uma foto na tela de ligar, em Cores e aparência.
- Para ligar mais rápido, ele muda a ordem em que alguns serviços do sistema começam. Se o computador ligar três vezes seguidas sem chegar à tela de senha, essa mudança sai sozinha.
- A senha nunca é guardada. A tela de senha guarda só quantos caracteres ela tem, para saber a hora de entrar.
- É um projeto feito em casa, dado como está, sem garantia.

## Quer mudar ou ajudar?

O projeto é livre: qualquer pessoa pode copiar, mudar e melhorar. O que está nesta página só muda quando o dono do projeto aceita, então ninguém estraga o original.

**Achou um defeito ou teve uma ideia?** Não precisa saber programar. Abra a aba [Issues](../../issues), clique em **New issue** e conte com as suas palavras. Precisa de uma conta gratuita no GitHub.

**Quer mandar uma melhoria?** Dá para fazer tudo pelo navegador:
1. Abra o arquivo que quer mudar e clique no lápis. O GitHub cria uma cópia do projeto na sua conta (isso se chama **fork**).
2. Faça a mudança, clique em **Commit changes** e depois em **Propose changes**.
3. Clique em **Create pull request** e explique o que melhorou. É um pedido para juntar a sua mudança ao projeto.
4. O dono olha, conversa com você se precisar e aceita ou não. Se aceitar, ela entra na próxima versão, para todo mundo.

**Quer fazer uma versão só sua?** Clique em **Fork**, no alto da página, e mude à vontade.

As regras do código, os testes e o cuidado com as atualizações de um fork estão no [COMO-MUDAR.md](COMO-MUDAR.md). O detalhe de cada arquivo está no [kit/LEIA-ME.txt](kit/LEIA-ME.txt).

O código é livre, com a [licença MIT](LICENSE). Este projeto não tem ligação com o Linux Mint, a Microsoft, o YouTube ou a Mozilla.

---

*In English: a free kit that makes Linux Mint 27 Xfce pretty, light and familiar for people coming from Windows, tuned for old computers. The interface is in Brazilian Portuguese.*
