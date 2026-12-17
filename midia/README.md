# Cortes de MP4 e conferência local

Use Python 3.10 ou mais recente com `ffmpeg` e `ffprobe` no PATH. Execute a partir da raiz do projeto. Escolha um diretório de destino que ainda não exista, fora do repositório, dentro de uma pasta gravável.

```sh
python3 midia/cortar.py dividir ../original.mp4 ../cortes --partes 2
python3 midia/cortar.py conferir ../original.mp4 ../cortes/parte-*.mp4
```

O primeiro comando copia as trilhas sem recodificar, corta em quadros-chave próximos às divisões de tempo e confere todas as partes antes de gravá-las no destino. Os tamanhos podem variar. Confira os arquivos se houver um limite de upload. O segundo comando repete a conferência na ordem dos argumentos.

O resultado em JSON contém durações e, para cada trilha, a contagem de pacotes e o SHA-256 da sequência dos hashes de cada pacote lido pelo ffprobe. O programa também compara codecs, resolução e metadados de projeção, aceita diferença total de duração inferior a 250 ms e decodifica amostras do começo, meio e fim de cada trecho. Os testes de reprodução usam a primeira trilha de vídeo e a primeira de áudio, quando houver.

O utilitário atende a MP4 não fragmentado com uma trilha de vídeo e uma descrição por trilha. Conserva os descritores esféricos GSpherical, sv3d e st3d quando presentes. Para CAMM, adapta uma cópia temporária e restaura os descritores da câmera em cada trecho. Reserve espaço para os trechos e, nesse caso, outra cópia do vídeo. O diretório de destino deve aceitar links físicos.

Mantenha o original. Os tempos e outros metadados do contêiner podem mudar. A conferência considera os pacotes expostos pelo ffprobe e não testa serviços remotos, a navegação em 360° ou o conteúdo semântico da telemetria.
