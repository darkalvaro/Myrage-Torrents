# Myrage Torrents

[Baixar a versão mais recente para Windows](https://github.com/darkalvaro/Myrage-Torrents/releases/latest)

Abra o executável e adicione links magnet ou arquivos .torrent. Para definir a prioridade, segure o botão esquerdo sobre o nome e arraste a linha para cima ou para baixo. Isso restaura a visualização por ordem da fila.

Em **Configurações → Fila**, ative ou desative a troca automática. Escolha o tempo sem dados e o período de medição da média (1 a 3600 segundos cada) e a velocidade mínima em KiB/s. Salvar mudanças nesses critérios reinicia a contagem.

Por padrão, com downloads aguardando, um item que passa 60 segundos sem dados ou fica abaixo de 64 KiB/s em média por 90 segundos vai para o fim da fila. O progresso é mantido e o app tenta novamente quando chega a vez dele. A verificação de arquivos fica fora dessa regra.

O verde indica transferência e o roxo indica conclusão. Escolha um dos nove temas em Configurações.

## Compilar no Windows

Use Python 3.12 de 64 bits. Execute na pasta do projeto.

```powershell
python -m pip install -r requirements.txt
python test_queue.py
python -m PyInstaller "Myrage Torrents.spec"
```

## Publicar uma atualização

1. Altere VERSION em updates.py para uma versão superior, por exemplo 6.4.0.
2. Compile e teste. Envie as alterações ao GitHub.
3. Em Releases, crie uma versão pública estável com a tag correspondente, por exemplo v6.4.0. Anexe o executável gerado em dist com o nome Myrage-Torrents.exe e marque a versão como a mais recente.

A cada abertura, o aplicativo consulta a última release estável no GitHub em segundo plano. Se houver uma versão superior, pergunta se você deseja atualizar. Ao confirmar, o aplicativo baixa e verifica o executável, salva a fila e reabre com a nova versão. Apenas enviar commits não dispara o aviso.
