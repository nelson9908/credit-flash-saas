# Crédito Flash SaaS — Orquestación Omnicanal con IA y Human-in-the-Loop

Solución empresarial de evaluación crediticia automatizada diseñada bajo el principio de **Gobierno de IA**:
> **La IA extrae y clasifica. Las reglas de negocio y el analista humano deciden.**

El sistema recibe solicitudes en lenguaje natural desde múltiples canales (WhatsApp, Telegram, Web Form), extrae los datos de forma determinista con un LLM (Temperatura 0 + JSON estricto), consulta un microservicio de buró crediticio (Mock de Datacrédito), aplica un semáforo de riesgo y registra trazabilidad completa (*audit trail*) en PostgreSQL. Los casos grises se enrutan automáticamente a una **Bandeja de Analista en Streamlit** que cierra el flujo vía webhook en **n8n**.

---

## Arquitectura del Sistema

    [WhatsApp / Telegram / Web Form]
                   |
                   v
      +-------------------------+
      |  n8n (Flujo 1: Intake)  |
      +-------------------------+
         |         |         |
         v         v         v
    [OpenAI LLM] [Datacrédito] [Motor de Reglas]
    (Temp 0 +    (FastAPI     (Semáforo: Auto-OK,
     JSON)        Mock:8006)   Auto-Reject, Gris)
                                     |
                                     v
                           +--------------------+
                           |  PostgreSQL 16     |
                           |  - applications    |
                           |  - audit_logs      |
                           +--------------------+
                                     ^
                                     | (Casos HUMAN_REVIEW)
                                     v
                           +--------------------+
                           | Bandeja Analista   |
                           | (Streamlit :8502)  |
                           +--------------------+
                                     |
                                     v (Webhook Aprobar/Rechazar)
                           +--------------------+
                           | n8n (Flujo 2)      |
                           | Cierre + Auditoría |
                           +--------------------+

---

## Stack Tecnológico

- **Orquestación:** n8n (Webhooks, Code Nodes, PostgreSQL, HTTP Request)
- **Extracción IA:** OpenAI `gpt-4o-mini` (`temperature: 0`, `response_format: json_object`)
- **Microservicio Buró:** Python 3.12 + FastAPI + Pydantic (Docker)
- **Persistencia y Auditoría:** PostgreSQL 16 (`credit_applications` + `audit_logs` con `JSONB` y `UUID`)
- **Interfaz Human-in-the-Loop:** Streamlit + Pandas + Psycopg2 (Docker)
- **Infraestructura:** Docker Compose con red interna aislada (`credit_flash_net`)

---

## Reglas del Semáforo y Casos de Prueba Deterministas

El microservicio Mock de Datacrédito (`/api/v1/credit-score`) ofrece 3 perfiles deterministas para pruebas reproducibles:

| Terminación Cédula | Perfil Buró | Puntaje | Mora Activa | Decisión del Semáforo |
| :--- | :--- | :---: | :---: | :--- |
| `...10` | Prime | 820 | No | `AUTO_APPROVED` |
| `...99` | Riesgo Alto | 380 | Sí (>90 días) | `AUTO_REJECTED` |
| `...50` | Zona Gris | 610 | No | `HUMAN_REVIEW` (va a Streamlit) |

---

## Despliegue Rápido (Quickstart)

1. Clonar el repositorio y configurar variables de entorno:

    cp .env.example .env

2. Levantar PostgreSQL, Datacrédito Mock y la Bandeja de Analista:

    docker compose up -d --build

3. Conectar tu contenedor de n8n a la red interna del proyecto:

    docker network connect credit_flash_net <nombre_contenedor_n8n>

4. Importar y activar los workflows de `n8n-workflows/` en n8n:
   - `01_credit_flash_intake.json`
   - `02_human_decision_webhook.json`

5. Abrir la Bandeja de Analista en `http://localhost:8502` y probar el endpoint de evaluación:

    POST http://<tu-n8n>:5678/webhook/credit-flash-apply
    {
      "channel": "telegram",
      "message": "Soy Andres Gomez, CC 1020304050. Mis ingresos son 4500000 al mes y pido un prestamo de 8000000."
    }

---

## Estructura del Proyecto

    credit-flash-saas/
    ├── analyst-ui/          # Bandeja Human-in-the-Loop (Streamlit + Docker)
    ├── datacredito-mock/    # Microservicio simulado de buró (FastAPI + Docker)
    ├── n8n-workflows/       # Workflows exportados de n8n (Intake + Cierre Humano)
    ├── postgres/            # Esquema SQL de solicitudes y audit_logs
    ├── docker-compose.yml   # Orquestación de contenedores
    ├── .env.example         # Plantilla de variables de entorno
    └── README.md

---

## Roadmap (v2.0)

- [ ] Adaptador nativo de **Telegram Bot API** con notificaciones asíncronas de aprobación/rechazo al chat del cliente.
- [ ] Integración con **WhatsApp Cloud API (Meta)** usando el mismo patrón de normalización omnicanal.
- [ ] Persistencia de `external_user_id` en PostgreSQL para cierre asíncrono *Human-in-the-Loop* por canal de origen.

---

## Autor

**Nelson Javier Rubio Martínez** — Systems & AI Automation Engineer
