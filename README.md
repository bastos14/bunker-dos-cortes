# cortes-gta-pipeline
Pipeline automatizado de edição de vídeos verticais com legendas (ffmpeg + Whisper)

## Aprovação pelo celular (sem Claude)
1. Rode a galeria (workflow "Fase 1+2"). Ao terminar, ela abre uma issue com a tabela de candidatos; o aviso chega no app do GitHub.
2. Confira os cortes na galeria (link na issue) e comente na issue: `aprovo 1,3,5` ou `aprovo todos`.
3. O workflow "Aprovar cortes por comentário" dispara a Fase 3 e avisa na mesma issue quando os cortes estiverem prontos.

Só o dono do repositório consegue aprovar; cada galeria aceita uma aprovação. Os testes ficam em `tests/` (`python3 -m unittest discover -s tests`).
