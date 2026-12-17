# ResolveAI v1.0 demo

This demonstration uses fictional policies and synthetic orders. The agent reads the business database and the approval service writes only a simulated action ledger.

## Prepare

From the project root, activate `resolveai`, initialize the synthetic database, and build the local policy index.

```sh
conda activate resolveai
python -m resolveai.db
python -m resolveai.knowledge build
python -m streamlit run resolveai/frontend/app.py --server.port 8501
```

Provision the reviewer code once in a separate terminal with `python -m resolveai.approvals`. Save the printed code privately. If a reviewer was provisioned earlier, reuse the original code from your local record.

## Customer and reviewer path

1. Open Streamlit at `http://127.0.0.1:8501`, choose **Customer Support Chat**, and select **Dev Rao** as the synthetic customer.
2. Start a conversation and ask `Can I cancel R-1005?`. The response shows the order status and citation `SYN-CAN-01`. Open **Latest policy evidence** to inspect the version, passage, score, and source. The Agent Workflow Inspector shows executed graph nodes and routes.
3. Select **Request review for R-1005**. This creates a scoped simulated proposal. Open **Human Approval Center** and enter the reviewer code. A human reviewer selects **Approve**, then separately selects **Execute simulated action**.
4. Return to chat. **My simulated review requests** shows `executed`. Order Management still shows `R-1005` as processing because execution is recorded only in the simulation ledger. Audit Logs shows the agent workflow events for the conversation.

Try `Status R-1002` as Dev Rao to see the generic unavailable response for an order owned by another customer. A request to perform a refund or cancellation directly in chat follows the unsupported action route. Save the private conversation resume code from the sidebar if you want to reopen this demo thread.

## Local recovery

The release directory `local_release/v1.0.0/` contains a sanitized source archive, a separate Git recovery bundle, and a checksum manifest. `git clone local_release/v1.0.0/resolveai-v1.0.0.bundle recovered-resolveai` restores commit history and tags locally. Extracting the source archive restores only committed source files. Neither artifact contains runtime data or model weights.
