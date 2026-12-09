# ClimeGreen en AWS siempre gratis (Terraform)

Despliega ClimeGreen con **Lambda + DynamoDB + CloudFront**, sin tocar
`src/`, `tests/`, `scripts/` ni `data/`: todo el código de despliegue vive
en este directorio `terraform/`. El handler de Lambda
(`terraform/lambda/handler.py`) adapta la app Flask existente y sustituye
el almacenamiento JSON/AppWrite por DynamoDB con el mismo contrato
(`load_data`, `add_record`, `save_data`).

Piezas y límites siempre gratis: Lambda (1M peticiones/mes), DynamoDB
(25 GB, 25 RCU/WCU; aquí se provisionan 5/5), CloudFront (1 TB y 10M
peticiones/mes), ACM y CloudWatch dentro de sus límites. Sin API Gateway
y sin OAC: con OAC el POST del formulario fallaría, porque AWS exige la
cabecera `x-amz-content-sha256` con la huella del cuerpo y un formulario
HTML no puede enviarla. En su lugar, CloudFront inyecta una cabecera
secreta que solo él conoce y el handler rechaza cualquier petición sin
ella, así que la URL directa de Lambda no sirve como puerta trasera.

## Requisitos

- Terraform >= 1.5
- Python 3.11+ con pip, o uv (para empaquetar Flask; ajusta
  `python_command` en `terraform.tfvars`: `py` o `python` en Windows,
  o `uv run python` si solo tienes uv, tras `uv sync` en la raíz)
- Credenciales AWS configuradas en local (`aws configure` o variables de
  entorno). Nunca en el repo.

## Despliegue en dos pasos

```bash
cd terraform
cp terraform.tfvars.example terraform.tfvars   # ajusta región y python_command
terraform init
terraform apply
```

El primer `apply` crea la tabla, la función y la distribución, y siembra
DynamoDB con los 1.825 registros del CSV la primera vez que la web carga.
Prueba la salida `cloudfront_url`.

Para el dominio propio:

1. Añade en Cloudflare el CNAME de validación que muestra la salida
   `acm_validation_records`.
2. Pon `enable_custom_domain = true` en `terraform.tfvars` y vuelve a
   ejecutar `terraform apply`.
3. Solo cuando la URL de CloudFront responda bien, cambia en Cloudflare el
   CNAME `climegreen` de `appwrite.network` al dominio de CloudFront que
   indica la salida `dns_next_step`.

## Notas

- La tabla DynamoDB lleva `prevent_destroy`: un `terraform destroy` no la
  borrará sin quitar antes esa protección a propósito.
- El estado de Terraform (`*.tfstate`) y el paquete construido (`build/`)
  están en `.gitignore` de este directorio; no se versionan.
- Si cambias código de la app, el paquete se reconstruye al detectar
  cambios en `handler.py`, `web.py` o el CSV semilla.
