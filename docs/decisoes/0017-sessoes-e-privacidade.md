# 0017 — Sessões, aceite e exclusão de dados

Data: 07/12/2026 · Implementação para revisão nas issues #92 e #93.

**Contexto.** A revisão do login identificou falta de aceite dos termos, tokens persistidos no navegador, tarefas anônimas compartilhadas e retenção de resultados e cache depois do encerramento da sessão. O manual já exige isolamento e exclusão ao fim da sessão sem opt-in.

**Decisão.** Usar sessão de conta ou de visitante em cookie HttpOnly, SameSite=Strict e Secure em produção. O aviso é versionado e a sessão registra a versão apresentada; contas registram versão e data do aceite no cadastro ou no próximo login. Guardar exige conta com aceite atual e armazenamento disponível. Cada tarefa nasce no banco com dono, sessão e prazo antes de entrar na fila. Sem guarda, logout remove os dados e a expiração é tratada a cada 30 segundos pelo backend, inclusive na partida; o prazo também bloqueia leitura e novas gravações. A exclusão cobre banco, originais, entrada, cache e trabalhos no Redis, com marcador temporário para impedir que um worker em execução recrie o cache. Limites de cadastro e login ficam no Redis. A futura consulta ao CNJ deverá exigir conta e termos atuais; não há integração CNJ neste checkout.

**Alternativa descartada.** Manter bearer em localStorage e compartilhar a identidade `anonimo`: isso preserva credenciais depois de fechar a tela e permite cruzar documentos entre visitantes. Apenas expirar o cache Redis também não resolve a retenção dos resultados no PostgreSQL.
