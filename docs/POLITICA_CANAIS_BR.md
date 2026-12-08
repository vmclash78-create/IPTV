# Política de integração de canais brasileiros

Este catálogo prioriza emissoras e órgãos brasileiros de acesso público.

## Fontes permitidas
- emissora, universidade ou órgão público que publique seu próprio stream;
- serviço FAST gratuito com autorização clara do detentor;
- fonte manual submetida à auditoria de disponibilidade, HTTPS e codec.

## Fontes bloqueadas
- canais pagos/premium, credenciais ou painéis IPTV;
- URLs sem titularidade verificável, endereços IP de terceiros e links que contornem autenticação;
- stream com DRM, geobloqueio ou termo de uso incompatível.

## Processo
1. A referência brasileira é usada somente para descoberta.
2. A fonte entra em `canais/manuais.txt` apenas após verificação de origem e disponibilidade.
3. `testar_canais.py` testa cada URL antes de publicá-la nas playlists.
4. Falhas transitórias não excluem uma fonte imediatamente; é necessário histórico de falhas.

## Referências consultadas
- `josemtocco/IPTV-BR`: descoberta de canais e sinal de disponibilidade.
- `iptv-com/epg`: referência de EPG brasileiro.
- Catálogos regionais brasileiros: somente para descoberta; não são copiados automaticamente.
