# Revisão de vídeos do Takeout

O revisor abre vídeos de um ou mais ZIPs do Google Takeout, agrupa por assunto ou data e guarda as escolhas em SQLite. Você pode definir álbum, título, comentário e data de cada vídeo, aplicar um álbum ao grupo inteiro ou ignorar itens. O histórico permite voltar a uma decisão.

## Uso local

Use Python 3.11 ou mais recente. Guarde os arquivos de trabalho em uma pasta separada do código. Os exemplos usam a pasta imediatamente acima do repositório.

```sh
python3 app.py --banco ../revisao.sqlite3 ../parte-a.zip ../parte-b.zip
```

Abra o endereço local impresso no terminal. O serviço escuta em `127.0.0.1`. Para voltar ao mesmo endereço, informe uma porta livre com `--porta`. Encerre com Ctrl+C. Para retomar, use o mesmo banco e os mesmos ZIPs na mesma ordem. Para outro conjunto, escolha um banco novo.

- O player lê os vídeos diretamente dos ZIPs. A prévia de compatibilidade usa FFmpeg e não altera o original.
- Com `--exif`, o ExifTool procura datas e localização. Isso pode exigir a leitura dos arquivos inteiros. A data encontrada no título tem prioridade sobre a da câmera. Confira as divergências sinalizadas.
- Um ID entre colchetes no fim do nome permite abrir o vídeo no YouTube. O parâmetro opcional `--fontes` lê um JSON com um objeto `videos` indexado por ID e um objeto `nomes` que associa títulos a listas de IDs. Use os campos `title`, `sent`, `duration` e `status` para complementar os metadados. Correspondências ambíguas ficam para revisão.
- Cada alteração registra uma revisão. Em caso de conflito entre abas, exporte as decisões pendentes antes de recarregar. Uma escolha de guardar só fica completa quando tiver álbum.

## Inventário e extração

```sh
python3 app.py --inventario ../inventario.json ../parte-a.zip ../parte-b.zip
python3 app.py --banco ../revisao.sqlite3 --extrair ../selecionados ../parte-a.zip ../parte-b.zip
```

A extração cria uma pasta nova. Cada vídeo escolhido recebe um nome numérico e conserva os bytes originais. O arquivo `selecionados.json` registra a origem, o SHA-256 conferido, a data e os campos para organização posterior. Um item ignorado ou ainda sem álbum permanece no ZIP.

## Outros utilitários

- [Visualizador offline e aplicativo macOS](offline/README.md)
- [Verificação de ZIPs em andamento](parcial/README.md)
- [Divisão de MP4, preservação de metadados esféricos e conferência de pacotes](midia/README.md)
- `python3 escutar.py ../video.mp4 --modelo ../modelo-local` transcreve amostras de áudio com FFmpeg, ffprobe, NumPy e faster-whisper. Use um modelo já disponível no disco. A saída pode incluir conversas privadas.

## Privacidade e escopo

Esta edição reúne o código reutilizável da revisão. Cada instalação usa seu próprio acervo. Mantenha inventários, transcrições, vídeos, bancos, relatórios, credenciais e HTML gerado fora do repositório. O navegador pode guardar rascunhos locais. Abrir links e players externos envolve os serviços indicados na tela.

O revisor não publica um site externo, não transfere vídeos ao Google Fotos e não altera o canal. Ações manuais, aprovações, regras de uma exportação específica e scripts de exclusão daquela execução ficaram fora desta edição.

## Testes

```sh
python3 -B -m unittest
python3 -B offline/testar.py
```

Os testes usam dados artificiais e não exigem acesso a uma conta.
