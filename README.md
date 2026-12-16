# tap-joblogic

Singer tap for the [Joblogic public API](https://apidocs.joblogic.com/), built with the Hotglue Singer SDK.

## Config

| Key | Required | Description |
|---|---|---|
| `client_id` | Yes | Joblogic API client ID |
| `client_secret` | Yes | Joblogic API client secret |
| `tenant_id` | Yes | Joblogic tenant GUID |
| `api_url` | No | API base URL. Default `https://staging-api.joblogic.com` |
| `token_url` | No | Identity server token URL. Default `https://staging-identityservice.joblogic.com/connect/token` |
| `start_date` | No | Earliest purchase order date raised to sync. Default `2000-01-01T00:00:00Z` |

Joblogic only accepts requests from allowlisted IPs.

## Streams

All streams are full-table: Joblogic's searches have no updated-since filter.

| Stream | Key | Source |
|---|---|---|
| `customers` | `UniqueId` | `Customer/GetAll` plus customer detail |
| `suppliers` | `Id` | `Supplier/GetAll` plus supplier detail |
| `tax_codes` | `UniqueId` | `taxcode/GetAll` |
| `nominal_codes` | `UniqueId` | `nominalcode/GetAll` |
| `invoices` | `UniqueId` | `Invoice/getall` plus job, PPM, grouped or SOR detail lines |
| `credits` | `UniqueId` | `Credit/getall` plus detail lines |
| `purchase_orders` | `Id` | `PurchaseOrder/getall` |
| `supplier_invoices` | `Id` | Supplier invoices and credits for each purchase order |

## Usage

```bash
uv venv --python 3.10 --seed .venv
uv pip install --python .venv/bin/python -e .
.venv/bin/tap-joblogic --config config.json --discover > catalog.json
.venv/bin/tap-joblogic --config config.json --catalog catalog.json
```
