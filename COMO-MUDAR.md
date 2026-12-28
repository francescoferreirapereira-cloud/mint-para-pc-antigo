# Como mudar o kit

Para quem quer mexer no código, ajudar ou fazer a sua própria versão.

O kit é usado por gente que não é da área técnica. Na tela, português simples e curto. Nunca coloque aqui nome, senha, rede, foto nem nada de quem usa.

O computador de referência é um notebook de 2012 com processador de 2 núcleos sem AVX2, 4 GB de memória, HD comum e tela 1366x768. Sistema: Linux Mint 27 Xfce (base Ubuntu 26.04), X11, Xfce 4.20.

## Regras
- Nada pode ficar rodando à toa nem baixar coisa sozinho. A central abre sob demanda e sai da memória. A única coisa que
  pergunta na internet sozinha é o `kit-conferir.desktop`, dois minutos depois de entrar. Ele só avisa. O `ao-passar.py`
  fica aberto, mas dormindo: só acorda quando o mouse entra na barra ou uma tecla é apertada (0,15 ms cada), e não guarda nada.
- Script nunca usa `rm`: o que sai vai para uma pasta de removidos. Todo instalador roda de novo sem estragar e tem `--desfazer`.
- Ajuste em `/etc` só em arquivo próprio (`.d/`), nunca editando arquivo de pacote: a atualização do Mint troca de volta.
- Não mexer em GRUB, fstab nem BIOS. No initramfs, só o `abertura/instalar-abertura.sh`, que faz o pacote
  novo ao lado, confere e troca de uma vez, e não toca no do Linux anterior. Só pacotes oficiais. Pacote novo entra na lista `falta` do `montar-visual.sh`; numa atualização ele não é instalado sozinho.
- Arquivo novo em `kit/` entra na lista de cópia do `montar-visual.sh`, em `PRECISA` do `publicar.py`, no `--desfazer` e no `kit/LEIA-ME.txt`.
- A tecla Windows sozinha é do `ao-passar.py`. Nunca ponha `Super_L` nos atalhos do Xfce: ele segura o teclado e Windows + seta para de funcionar.
  Ele só ouve, nunca segura: pegar a tecla e devolver (`XAllowEvents`) deixou a seta presa repetindo num computador lento.
  Nas teclas de janela do Xfce, só uma tecla por ação: com duas, só uma funciona.
- Sair com erro do `montar-visual.sh --atualizar` faz o notebook voltar sozinho para a versão de antes. O fim dele confere se a barra ficou de pé.
- A barra é religada só por `posicao.religar()`. `xfce4-panel -r`, `--quit` e `Terminate(true)` às vezes deixam a pessoa sem barra.
- Cor e posição usam a trava `posicao.uma_por_vez()`.
- Texto na tela: curto, sem palavra técnica.
- A tela de senha (`tela.py`) nunca pode trancar ninguém do lado de fora: qualquer erro dela tem que encerrar o programa,
  e aí o `kit-tela` abre a `lightdm-gtk-greeter`. Não engula erro ali. Ela usa só o que o Mint já traz (ctypes no lugar do
  pacote gir1.2-lightdm-1), para uma atualização não depender de instalar pacote.

## O que não vale tentar (já foi medido)
zram junto com swap no HD, swappiness 10, `min_ttl_ms`, preload, `mitigations=off`, kernel alternativo, pacotes amd64v3, ClamAV ligado, OpenSnitch, lista grande no `/etc/hosts`.

## Onde fica cada coisa
- `central-rapida.py`: janela, cores, fotos. Páginas extras são arquivos ao lado com `NOME`, `DICA` e `pagina(central)`.
- `posicao.py`: único lugar que configura painéis. Painel 1, 3 e 4 = barra; 2 = dock. Escondida, a dock deixa um risquinho na beirada: é a janela `XfcePanelWindowHidden` do painel.
- `configuracoes.py`: a janela de Configurações, com busca. Usa as funções e as páginas da central. É ela que o menu, a busca e Windows + I abrem;
  a do Mint (`xfce4-settings-manager`) fica escondida, em Mais ajustes. Numa volta para a versão 5 ela abre a do Mint sozinha.
- `seguranca.py`, `atualizar.py`, `abertura.py`: páginas extras. A troca da senha do PC fica em `configuracoes.py` (`trocar_senha`, que chama o `passwd`). `ao-passar.py`: abre a central com o mouse em cima do botão, e o menu na tecla Windows.
  Trocou cor, barra, foto ou letras: chama `janela.lembrar(texto, antes, volta)` e o Desfazer aparece por quinze segundos (também Ctrl + Z).
  `da_foto` no `kit-visual.json`: a cor acompanha a foto de fundo (`cor_da_foto`, na central). Esconder a dock: `posicao.ESCONDER` (0 nunca, 1 se precisar, 2 sempre).
  No menu cabem 16 fixados sem rolar (`posicao.MENU`, uma medida para cada tamanho de letra). O laboratório tem menos programas: confira com todos.
- `procurar.py`: a janela Procurar arquivos (fixada no menu, e Windows + S). Lê os nomes ao abrir e quando a pessoa volta para ela, e não guarda lista.
  O que está na lixeira tem o botão Restaurar. As linhas "Procurar na internet, nos meus
  arquivos e no YouTube" (`posicao.PROCURAR`) só aparecem quando nenhum programa combina com o que foi digitado. É assim no programa do menu e não dá para mudar.
  E ele combina letras soltas ("aula" acha a Calculadora). Por isso as palavras comuns de arquivo têm uma linha própria, que vem primeiro.
- `janelas.py`: lista, fecha e força as janelas, para a página "Fechar programa travado" (Ctrl + Alt + Del).
- `abrir-site.py`: os ícones do YouTube, Word e PowerPoint vão para a aba que já está aberta. `tirar-print.py`: as teclas de print.
  `escritorio.py`: LibreOffice sem boas-vindas, salvando como o Word e com os desenhos dos botões claros quando as janelas são escuras. `programa-do-windows.py`: explica o que fazer com um .exe.
- `abertura/`: a foto e a frase que aparecem ao ligar. Só entra se a pessoa pedir na central, com senha. A foto e a frase
  ficam em `~/.local/share/kit-abertura`, só no notebook: nunca ponha as de ninguém aqui.
  Se existir `/etc/kit-notebook/abertura-fixa`, quem montou o notebook já escolheu a abertura: a central não mostra a opção
  e o `kit-sistema --abertura` recusa. Para soltar: `sudo mv /etc/kit-notebook/abertura-fixa /etc/kit-notebook/abertura-solta`.
- `tema.py`: gera em `~/.themes/Kit-...` o tema das janelas. As cores "Programas" e "Pastas" são variantes do Mint-Y.
  Limite conhecido: programa aberto como administrador não enxerga essa pasta e aparece no visual padrão do GTK.
- `tela-de-bloqueio/tela.py`: tela de entrada e de bloqueio. Quando a senha é trocada ela esquece o tamanho da velha: na primeira vez entra sozinha 1,5 s depois da última tecla. O `gtk.css` e o `lightdm-gtk-greeter.conf` são da de reserva.
- `ligeiro.py`: abre os programas do kit com o Python já traduzido (guarda em `__pycache__`, ao lado deles). Comando novo do kit passa por ele.
  Se o programa não abre, aparece um aviso e o defeito fica em `erros.txt`, que vai no relatório. Ele reconhece a hora de abrir pelos nomes
  `do_startup`, `do_activate` e `do_command_line`: monte a janela dentro deles. Peça sempre a versão do Gtk e a do Gdk: onde também há GTK 4, só a do Gtk não basta.
  Os desenhos prontos da central ficam em `pinturas/`, na pasta do kit montado, e se refazem sozinhos.
- `desempenho/`, `tela-de-bloqueio/`, `seguranca/`, `atualizador/`: partes do sistema. Se um arquivo delas mudar, o notebook pede a senha para terminar.
  O `kit-sistema` só atualiza parte que já está no notebook: **parte nova nunca chega por atualização**. Coisa nova do sistema vai dentro de uma
  que já existe, numa pasta com o seu `instalar-NOME.sh`, que guarda uma cópia dele em `/usr/local/lib/kit-ligar`. Assim, voltar para uma versão que não a tinha tira ela.
- `desempenho/ligar/`: ligar mais rápido. `systemd-user-sessions.service` em `/etc` é o arquivo perigoso: vazio, ninguém entra. Por isso é escrito por
  último, de uma vez, e o `kit-ligar-guarda` tira tudo depois de três ligadas ruins. Aí ele não volta numa atualização: conserto novo ganha outro número em `vez`.
  `medir/` anota o tempo de cada ligada em `/var/lib/kit-medidas/resumo.txt` (vai no relatório). `fundo/` deixa as tarefas do sistema para depois.
  `kit-adiantar` lê de uma vez, na ordem do disco, os arquivos que toda ligada usa. Ele aprende sozinho em duas ligadas (`lista-1` é a tela de
  senha, `lista-2` é a área de trabalho), então a primeira ligada boa é a terceira. As listas ficam em `/var/lib/kit-ligar`, só no notebook.
  Depois delas ele lê o Firefox inteiro, com prioridade parada. Pedido de leitura (`WILLNEED`) maior que 128 KB é cortado pelo Linux sem avisar: peça aos pedaços.

## Mudança de configuração que já existe
`--atualizar` só acrescenta o que falta e respeita o que a pessoa mudou. Para mudar um valor que já existe, use `kit/migrar.sh`. Ele recebe o número da versão que estava montada e roda antes do `posicao.py --atualizar`:
```bash
#!/bin/bash
[ "$1" -lt 5 ] && xfconf-query -c xfce4-panel -p /plugins/plugin-1/menu-width -s 640
exit 0
```
Ele pode rodar mais de uma vez e também roda em quem pula versões. Mantenha os blocos antigos.

## Testar
`sudo testes/laboratorio.sh` monta um sistema de mentira numa pasta (precisa de debootstrap, uns 10 minutos na primeira vez). Depois:
- `testes/conferir.sh`, sempre: instala, troca cor e posição, tenta enganar o atualizador, corta a luz no meio, volta e desfaz.
- `testes/tecla-windows.sh`, `testes/mouse-na-central.sh` e `testes/abrir-site.sh` (precisa do Firefox): se mexeu nessas partes.
- `testes/paginas-novas.sh`: Fechar programa travado, volume de cada programa, Sobre este notebook e o botão direito da área de trabalho.
- `testes/procurar-e-desfazer.sh`: busca de arquivos, Desfazer, foto em pé, cor tirada da foto, menu com letras grandes e esconder a dock.
- `testes/tela-de-senha.sh`: se mexeu na tela de senha. Só numa máquina virtual; leia o começo do arquivo.

Demoram, então rode juntos: `sudo testes/separado.sh NOME testes/conferir.sh > conferir.txt &` dá a cada um um computador de mentira só dele.

Se mexeu em `abertura/`, teste numa máquina virtual que liga de verdade, cortando a luz no meio e logo depois da troca. As fotos ficam em `testes/saida/`.

## Publicar
Só o dono do projeto publica, porque só ele tem a chave que assina. Quem quiser ajudar manda um pull request.

`python3 publicar.py --chave CAMINHO --novidade "O que a pessoa vai notar"` confere, empacota e assina. Cabem até seis novidades. O número da versão muda sozinho. O push na `main` já vale para todo mundo, em até 5 minutos. A chave secreta nunca entra no repositório.

Se uma versão sair errada, publique outra com o conserto: número menor ou repetido é recusado.

## Fazer a sua própria versão
Num fork, o botão Atualizações continuaria trazendo a versão deste repositório. Antes de usar:
1. Crie a sua chave: `ssh-keygen -t ed25519 -f chave-do-kit`. Guarde bem o arquivo sem `.pub`: sem ele não dá para publicar versões novas.
2. Ponha a parte pública em `kit/chave`, mantendo o começo da linha (`kit-notebook namespaces="kit-notebook"`).
3. Troque `ENDERECO` em `kit/atualizar.py` pelo endereço do seu repositório.
4. Rode o `publicar.py` com a sua chave.
