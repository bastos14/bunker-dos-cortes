# bunker-dos-cortes
Pipeline automatizado de edição de vídeos verticais com legendas (ffmpeg + Whisper)


## Aprovação pelo celular (sem Claude)
1. Rode a galeria (workflow "Fase 1+2"). Ao terminar, ela abre uma issue com a tabela de candidatos; o aviso chega no app do GitHub.
2. Confira os cortes na galeria (link na issue) e comente na issue: `aprovo 1,3,5` ou `aprovo todos`.
3. O workflow "Aprovar cortes por comentário" dispara a Fase 3 (um job por corte) e avisa na mesma issue quando os cortes estiverem prontos e entregues.

Só o dono do repositório consegue aprovar; cada galeria aceita uma aprovação. Os testes ficam em `tests/` (`python3 -m unittest discover -s tests`).

## Entrega ao Dropbox para a Muse (Fase 3)
Depois de editar os cortes aprovados, a Fase 3 grava no Dropbox (pasta do app `bunker-dos-cortes-claude`, subpasta `Bunker de Cortes`) um par de arquivos por corte e por rede (TikTok e YouTube): o vídeo e um `.txt` com título, legenda, hashtag, data e hora, no padrão `BunkerDosCortes_Rede_AAAA-MM-DD_Titulo`. A Muse lê dessa pasta e programa. Nada é publicado por este repositório.
- Segredo necessário: `RCLONE_CONF` (conteúdo do `rclone.conf` do app com acesso a uma pasta só). Sem ele o passo é pulado com aviso.
- Horários: `entrega.horarios` no `config.yaml` (próximo horário livre, no mínimo 3 h à frente). Os horários já usados ficam em `_agenda/agenda.json` no Dropbox, fora da pasta que a Muse lê.
- Hashtag obrigatória, marca d'água e o gate de permissão não foram alterados.
- Testes sem Dropbox: `python3 -m unittest discover -s tests`. A entrega roda num job próprio (`entregar`) depois de todos os cortes, juntando os manifestos de cada um. Testado no GitHub Actions apenas na versão anterior (edição simples); esta versão ainda não rodou.
