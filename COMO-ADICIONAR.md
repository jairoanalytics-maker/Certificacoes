# Como adicionar um certificado

A página se monta sozinha. Você só precisa subir o arquivo e, se quiser, preencher os dados.

## 1. Suba o arquivo na pasta certa

| Categoria | Pasta |
|---|---|
| Certificados de TI | `certificados/ti/` |
| Engenharia de Produção | `certificados/engenharia/` |
| Certificados Internacionais | `certificados/internacional/` |

No GitHub: abra a pasta → **Add file** → **Upload files** → arraste o PDF (ou PNG/JPG) → **Commit changes**.

> Dica: use nomes simples, sem espaços nem acentos. Ex.: `python-ciencia-de-dados.pdf`

## 2. Preencha os dados (opcional, mas deixa bem mais bonito)

Abra `certificados.yml` → ícone de lápis → adicione no final:

```yaml
- arquivo: certificados/ti/python-ciencia-de-dados.pdf
  titulo: Python para Ciência de Dados
  instituicao: Nome da instituição
  data: 2025-08
  horas: 40
```

Depois clique em **Commit changes**.

## 3. Pronto

Em cerca de 1 minuto a automação gera o card (com a miniatura do certificado), atualiza os contadores
e reorganiza a página — os mais recentes aparecem primeiro em cada categoria.
