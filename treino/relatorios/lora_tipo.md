# BERTimbau + LoRA contra o baseline — tipo de documento

Base `neuralmind/bert-base-portuguese-cased`, LoRA r=8 em query/value (298,757 parâmetros treináveis), 1 épocas, 512 tokens, device mps, lote completo; 4121 s de treino.

| Divisão | F1 macro | Acurácia | Fase trocada | ECE | Cobertura com abstenção |
|---|---:|---:|---:|---:|---:|
| validacao | 0.927 | 0.966 | 29 | 0.007 | 95.6% |
| teste | 0.898 | 0.961 | 33 | 0.007 | 94.9% |

Baseline TF-IDF + LR (validação): F1 macro 0.962.

**Decisão (regra 0004):** não promove — ganho de F1 macro -0.035 < 0.02 na validação.
