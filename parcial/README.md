# Conferir um ZIP em andamento

Execute a partir da raiz do projeto com Python 3. A verificação usa apenas a biblioteca padrão.

```sh
python3 -m parcial.acompanhar arquivo.zip.part
python3 -m unittest parcial.test_parcial
```

A ferramenta abre o arquivo local em modo de leitura e considera o tamanho observado naquele momento. Execute de novo depois que mais dados chegarem. Cada execução relê as entradas desde o início e imprime uma linha JSON por arquivo conferido. A saída pode conter nomes pessoais. Mantenha-a fora do repositório.

O leitor confere o tamanho e o CRC-32 e calcula o SHA-256 do conteúdo descompactado em memória, por blocos. Reconhece entradas armazenadas ou Deflate, com tamanho no cabeçalho local ou descritor assinado de 32 ou 64 bits. Para um descritor, espera também a assinatura do cabeçalho seguinte ou do diretório central.

Use apenas com ZIPs de origem conhecida e gravados em sequência. A leitura para no primeiro trecho incompleto. Um descritor ausente, sem assinatura ou inconsistente pode deixar o restante do arquivo em espera. Entradas criptografadas, métodos de compressão diferentes e itens com mais de 100 GiB são recusados. O monitor tolera acréscimos ao final e não detecta toda alteração no meio do arquivo.

Um resultado bem-sucedido confirma somente as entradas emitidas. Confira o ZIP completo e seu índice central quando a transferência terminar.
