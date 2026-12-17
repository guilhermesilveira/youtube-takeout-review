# Revisor local

A partir da raiz do projeto, com Python 3.10 ou superior, gere uma página para um ZIP do Takeout ou para um inventário JSON. Escolha uma pasta existente fora do repositório. Cada saída incorpora os dados da lista.

```sh
python3 offline/gerar.py ~/Downloads/parte.zip ~/Downloads/revisao.html
python3 offline/gerar.py ~/Downloads/inventario.json ~/Downloads/Revisar.app
```

O pacote `.app` requer macOS 13 ou superior, Swift e as ferramentas de desenvolvimento da Apple. O script compila e assina o aplicativo para uso local. Cada saída reúne uma parte. Em um JSON com várias partes, o parâmetro `--parte N` seleciona os itens pelo campo `part`. Em um ZIP avulso, ele define a numeração para a exportação das decisões. Com um ZIP, use `--exif` para consultar o ExifTool instalado no sistema ou `--camm` para procurar a primeira posição GPS válida em trilhas CAMM de arquivos MP4 e MOV. A verificação pode ler o vídeo inteiro.

O JSON aceita `rows` com `number` positivo e único e `title` por vídeo. Campos opcionais incluem `filename`, `member`, `bytes`, `duration` em segundos, `sent`, `id`, `status`, `existing` (link do Google Fotos) e `meta` com `date`, `time`, `source` e `location`. Use `unmatched: true` quando o ID for incerto.

A seleção funciona sem servidor. O HTML permite abrir links externos. O app também oferece o player para vídeos identificados como públicos ou não listados. Esses acessos exigem internet. O aparelho mantém rascunhos locais separados por inventário. Use **Salvar decisões** para exportar o JSON. Salvar não envia nem exclui vídeos.

Execute `python3 offline/testar.py` para verificar o modelo HTML e a leitura de uma trilha artificial.
