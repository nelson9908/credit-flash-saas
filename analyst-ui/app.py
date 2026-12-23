import json
import os
import pandas as pd
import psycopg2
import psycopg2.extras
import requests
import streamlit as st

st.set_page_config(
    page_title="Crédito Flash — Bandeja de Analista",
    page_icon="🏦",
    layout="wide",
)

DB_HOST = os.getenv("POSTGRES_HOST", "postgres")
DB_PORT = os.getenv("POSTGRES_PORT", "5432")
DB_NAME = os.getenv("POSTGRES_DB", "credit_flash_db")
DB_USER = os.getenv("POSTGRES_USER", "credit_admin")
DB_PASS = os.getenv("POSTGRES_PASSWORD", "")
N8N_WEBHOOK_URL = os.getenv("N8N_DECISION_WEBHOOK_URL", "").strip()


def get_connection():
    return psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASS,
    )


def fetch_applications(status_filter=None):
    query = """
        SELECT
            id::text AS id,
            created_at,
            channel,
            applicant_name,
            document_id,
            declared_income,
            requested_amount,
            extracted_json,
            bureau_reference_id,
            bureau_score,
            bureau_has_mora,
            bureau_max_capacity,
            bureau_raw_response,
            status,
            decision_reason,
            reviewer_name,
            reviewer_notes,
            reviewed_at
        FROM credit_applications
    """
    params = []
    if status_filter:
        query += " WHERE status = %s"
        params.append(status_filter)
    query += " ORDER BY created_at DESC;"

    with get_connection() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(query, params)
            return cur.fetchall()


def fetch_audit_logs(application_id):
    query = """
        SELECT created_at, actor, action, details
        FROM audit_logs
        WHERE application_id = %s::uuid
        ORDER BY created_at ASC;
    """
    with get_connection() as conn:
        with conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor) as cur:
            cur.execute(query, (application_id,))
            return cur.fetchall()


def submit_decision(app_id, decision, reviewer_name, reviewer_notes):
    if N8N_WEBHOOK_URL:
        payload = {
            "application_id": app_id,
            "decision": decision,
            "reviewer_name": reviewer_name,
            "reviewer_notes": reviewer_notes,
        }
        resp = requests.post(N8N_WEBHOOK_URL, json=payload, timeout=15)
        resp.raise_for_status()
        return "webhook"

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE credit_applications
                SET status = %s,
                    reviewer_name = %s,
                    reviewer_notes = %s,
                    reviewed_at = CURRENT_TIMESTAMP,
                    updated_at = CURRENT_TIMESTAMP
                WHERE id = %s::uuid;
                """,
                (decision, reviewer_name, reviewer_notes, app_id),
            )
            cur.execute(
                """
                INSERT INTO audit_logs (application_id, actor, action, details)
                VALUES (%s::uuid, %s, %s, %s::jsonb);
                """,
                (
                    app_id,
                    f"analyst:{reviewer_name}",
                    f"HUMAN_{decision}",
                    json.dumps({"notes": reviewer_notes, "mode": "direct_db"}),
                ),
            )
        conn.commit()
    return "direct_db"


st.title("🏦 Crédito Flash — Gobierno de IA y Revisión Humana")
st.caption("La IA extrae y clasifica. Las reglas y el analista deciden.")

if N8N_WEBHOOK_URL:
    st.sidebar.success("Modo Webhook n8n: ACTIVO")
else:
    st.sidebar.info("Modo DB Directo (configura N8N_DECISION_WEBHOOK_URL en .env para cerrar vía n8n)")

analyst_name = st.sidebar.text_input("Nombre del Analista", value="Nelson Rubio")
if st.sidebar.button("🔄 Actualizar Bandeja"):
    st.rerun()

try:
    all_apps = fetch_applications()
except Exception as exc:
    st.error(f"Error conectando a PostgreSQL: {exc}")
    st.stop()

total_count = len(all_apps)
pending_review = [a for a in all_apps if a["status"] == "HUMAN_REVIEW"]
approved_count = sum(1 for a in all_apps if a["status"] in ("APPROVED", "AUTO_APPROVED"))
rejected_count = sum(1 for a in all_apps if a["status"] in ("REJECTED", "AUTO_REJECTED"))

c1, c2, c3, c4 = st.columns(4)
c1.metric("Total Solicitudes", total_count)
c2.metric("Pendientes Revisión Humana", len(pending_review))
c3.metric("Aprobadas", approved_count)
c4.metric("Rechazadas", rejected_count)

tab_review, tab_history = st.tabs(["🕵️ Bandeja de Revisión Humana", "📜 Historial y Audit Trail"])

with tab_review:
    if not pending_review:
        st.success("No hay solicitudes pendientes de revisión humana en este momento.")
    else:
        for app_row in pending_review:
            app_id = app_row["id"]
            title = (
                f"Solicitud {app_id[:8]} | {app_row['applicant_name'] or 'Sin nombre'} "
                f"| CC {app_row['document_id']} | Monto: ${float(app_row['requested_amount']):,.0f}"
            )
            with st.expander(title, expanded=True):
                col_a, col_b, col_c = st.columns(3)
                col_a.write(f"**Canal:** {app_row['channel']}")
                col_a.write(f"**Ingresos Declarados:** ${float(app_row['declared_income']):,.0f}")
                col_a.write(f"**Monto Solicitado:** ${float(app_row['requested_amount']):,.0f}")

                col_b.write(f"**Puntaje Datacrédito:** {app_row['bureau_score']}")
                col_b.write(f"**Mora Activa:** {'Sí' if app_row['bureau_has_mora'] else 'No'}")
                cap = float(app_row["bureau_max_capacity"] or 0)
                col_b.write(f"**Capacidad Máx.:** ${cap:,.0f}")

                col_c.write(f"**Ref. Buró:** {app_row['bureau_reference_id'] or 'N/A'}")
                col_c.write(f"**Motivo Semáforo:** {app_row['decision_reason'] or 'Caso gris'}")

                with st.popover("Ver JSON extraído y respuesta del buró"):
                    st.write("**JSON Extraído (LLM):**")
                    st.json(app_row["extracted_json"] or {})
                    st.write("**Respuesta Datacrédito:**")
                    st.json(app_row["bureau_raw_response"] or {})

                notes = st.text_area(
                    "Observaciones del analista (obligatorio para trazabilidad)",
                    key=f"notes_{app_id}",
                    placeholder="Ej. Se verifica estabilidad laboral y capacidad de pago ajustada.",
                )

                b_approve, b_reject = st.columns(2)
                if b_approve.button("✅ Aprobar Crédito", key=f"approve_{app_id}", type="primary"):
                    if not notes.strip():
                        st.warning("Agrega una observación antes de aprobar.")
                    else:
                        try:
                            mode = submit_decision(app_id, "APPROVED", analyst_name, notes.strip())
                            st.success(f"Solicitud aprobada ({mode}).")
                            st.rerun()
                        except Exception as exc:
                            st.error(f"Error enviando decisión: {exc}")

                if b_reject.button("❌ Rechazar Crédito", key=f"reject_{app_id}"):
                    if not notes.strip():
                        st.warning("Agrega una observación antes de rechazar.")
                    else:
                        try:
                            mode = submit_decision(app_id, "REJECTED", analyst_name, notes.strip())
                            st.success(f"Solicitud rechazada ({mode}).")
                            st.rerun()
                        except Exception as exc:
                            st.error(f"Error enviando decisión: {exc}")

with tab_history:
    if not all_apps:
        st.info("Aún no existen solicitudes registradas.")
    else:
        df = pd.DataFrame(all_apps)[
            [
                "id",
                "created_at",
                "channel",
                "applicant_name",
                "document_id",
                "requested_amount",
                "bureau_score",
                "status",
                "reviewer_name",
            ]
        ]
        st.dataframe(df, use_container_width=True, hide_index=True)

        selected_id = st.selectbox(
            "Inspeccionar Audit Trail de la solicitud:",
            options=[a["id"] for a in all_apps],
        )
        if selected_id:
            logs = fetch_audit_logs(selected_id)
            if logs:
                st.dataframe(pd.DataFrame(logs), use_container_width=True, hide_index=True)
            else:
                st.info("Sin registros en audit_logs para esta solicitud.")
