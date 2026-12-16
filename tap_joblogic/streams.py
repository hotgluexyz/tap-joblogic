"""Stream type classes for tap-joblogic.

Joblogic exposes no updated-at filter on these searches, so every stream is
full-table. Downstream jobs skip records already passed to accounts.
"""

from __future__ import annotations

from typing import Any

from hotglue_singer_sdk import typing as th
from typing_extensions import override

from tap_joblogic.client import JoblogicStream

S, N, B, I, D = th.StringType, th.NumberType, th.BooleanType, th.IntegerType, th.DateTimeType


def props(*names: str, kind=S) -> list[th.Property]:
    return [th.Property(name, kind) for name in names]


ADDRESS = props("Address", "Address1", "Address2", "Address3", "Address4", "Postcode")

CONTACT = th.ObjectType(
    *props("Id", "FirstName", "LastName", "Telephone", "Email", "Position"),
    th.Property("IsPrimary", B),
)

# One line shape for every invoice/credit kind. Detail endpoints name the
# nominal and tax references differently per kind; normalize_line maps them.
LINE = th.ObjectType(
    *props("UniqueId", "JobUniqueId", "JobNumber", "Description"),
    *props(
        "PricePerUnit",
        "Quantity",
        "TotalExcludingVat",
        "TotalIncludingVat",
        "TotalVatAmount",
        "Discount_Amount",
        "Discount_Percentage",
        "VatRateValue",
        kind=N,
    ),
    *props("NominalCodeId", "NominalCodeDescription", "TaxCodeId", "TaxCodeDescription"),
    th.Property("OriginalInvoiceLineUniqueId", S),
)

LINE_ALIASES = {
    "NominalCodeUniqueId": "NominalCodeId",
    "TaxCodeUniqueId": "TaxCodeId",
    "TaxRateUniqueId": "TaxCodeId",
}


def normalize_line(line: dict) -> dict:
    out = {LINE_ALIASES.get(k, k): v for k, v in line.items()}
    out["UniqueId"] = str(out.get("UniqueId") or out.get("Id") or "") or None
    return out


class CustomersStream(JoblogicStream):
    """Customers, enriched with their detail record (address lines, VAT, billing)."""

    name = "customers"
    path = "/api/v1/Customer/GetAll"
    primary_keys = ["UniqueId"]
    replication_key = None
    search_body = {"IncludeInactive": True}

    schema = th.PropertiesList(
        th.Property("Id", I),
        th.Property("UniqueId", S),
        th.Property("Name", S),
        th.Property("Active", B),
        *ADDRESS,
        *props("Contact", "EmailAddress", "Telephone", "CustomerTelephone"),
        *props("AccountNumber", "CustomReference", "ReferenceNumber", "ExternalId", "CustomerType"),
        th.Property("Contacts", th.ArrayType(CONTACT)),
        th.Property("Tags", th.ArrayType(S)),
        th.Property(
            "AdditionalDetails",
            th.ObjectType(
                th.Property("VATNumber", S),
                th.Property(
                    "BillingDetails",
                    th.ObjectType(
                        th.Property("EnableBillingAddress", B),
                        *props("Name", "Address1", "Address2", "Address3", "Address4"),
                        *props("Postcode", "Telephone", "EmailAddress", "AccountNumber"),
                    ),
                ),
                th.Property(
                    "InvoiceDetails",
                    th.ObjectType(
                        th.Property("PaymentDue", I),
                        th.Property("PaymentTerm", I),
                        th.Property("MethodOfPayment", I),
                    ),
                ),
                th.Property("AccountManager", S),
                th.Property("Active", B),
            ),
        ),
    ).to_dict()

    @override
    def post_process(self, row: dict, context: dict | None = None) -> dict | None:
        detail = self.request_json(
            "GET",
            "/api/v1/Customer",
            {"id": row["UniqueId"], "includeAdditionalDetails": "true"},
        )
        detail.pop("Id", None)  # GUID here; the list's Id is the integer ID
        detail.pop("IntId", None)
        return {**row, **detail}


class SuppliersStream(JoblogicStream):
    """Suppliers, enriched with their detail record (address lines, contact)."""

    name = "suppliers"
    path = "/api/v1/Supplier/GetAll"
    primary_keys = ["Id"]
    replication_key = None
    search_body = {"IncludeInactive": True}

    schema = th.PropertiesList(
        th.Property("Id", S),
        th.Property("Name", S),
        th.Property("Active", B),
        *ADDRESS,
        *props("Telephone", "Email", "EmailAddress"),
        *props("AccountNumber", "CustomReference", "ReferenceNumber", "ExternalId"),
        th.Property(
            "AdditionalDetails",
            th.ObjectType(
                th.Property(
                    "PrimaryContact",
                    th.ObjectType(
                        *props("FirstName", "LastName", "PrimaryTelephone"),
                        *props("SecondaryTelephone", "Email", "Position"),
                    ),
                ),
            ),
        ),
    ).to_dict()

    @override
    def post_process(self, row: dict, context: dict | None = None) -> dict | None:
        detail = self.request_json(
            "GET", "/api/v1/Supplier", {"id": row["Id"], "includeAdditionalDetails": "true"}
        )
        return {**row, **detail}


class TaxCodesStream(JoblogicStream):
    name = "tax_codes"
    path = "/api/v1/taxcode/GetAll"
    primary_keys = ["UniqueId"]
    replication_key = None
    search_body = {"IncludeInactive": True}

    schema = th.PropertiesList(
        *props("UniqueId", "Code", "Description"),
        th.Property("Value", N),
        th.Property("IsDefault", B),
    ).to_dict()


class NominalCodesStream(JoblogicStream):
    name = "nominal_codes"
    path = "/api/v1/nominalcode/GetAll"
    primary_keys = ["UniqueId"]
    replication_key = None
    search_body = {"IncludeInactive": True}

    schema = th.PropertiesList(
        *props("UniqueId", "Code", "Description"),
        th.Property("NominalCodeType", I),
    ).to_dict()


# Shared by sales invoices and credits: the search row plus detail lines.
DOCUMENT_PROPERTIES = [
    th.Property("Type", I),
    th.Property("Id", I),
    *props("UniqueId", "InvoiceNumber", "CreditNumber", "DraftReference"),
    th.Property("CustomerId", I),
    *props("CustomerUniqueId", "CustomerName", "CustomerAccountNumber"),
    th.Property("SiteId", I),
    th.Property("SiteName", S),
    th.Property("JobId", I),
    *props("JobNumber", "JobDescription", "Description", "OrderNumber", "AccountNumber"),
    th.Property("PPMContractId", S),
    th.Property("DateRaised", D),
    th.Property("PaymentDueDate", D),
    *props("TotalExcludingVat", "TotalIncludingVat", "TotalVatAmount", kind=N),
    *props("GlobalDiscount", "GrandTotal", kind=N),
    th.Property("Name", S),
    *ADDRESS,
    *props("Terms", "Notes", "CreditReason"),
    th.Property("IsDraft", B),
    th.Property("IsCredit", B),
    th.Property("IsSuspended", B),
    th.Property("IsFrozen", B),
    th.Property("PassedToAccounts", B),
    th.Property("SyncStatus", I),
    *props("SageDocumentReference", "SageDocumentReferenceKind"),
    th.Property("InvoiceUniqueId", S),
    th.Property("Lines", th.ArrayType(LINE)),
]

# Search-row Type -> (detail path, ID param, ID field). 0 = job, 1 = PPM,
# 2 = customer grouped, 3 = SOR. Types 0, 2 and 3 are confirmed against the
# sandbox; PPM follows the documented endpoint.
INVOICE_DETAIL = {
    0: ("/api/v1/Invoice/GetById", "id", "Id"),
    1: ("/api/v1/Invoice/PPM/GetById", "uniqueId", "UniqueId"),
    2: ("/api/v1/Invoice/CustomerGrouped/GetById", "uniqueId", "UniqueId"),
    3: ("/api/v1/Invoice/GetById", "id", "Id"),
}
CREDIT_DETAIL = {
    0: ("/api/v1/Credit/GetById", "uniqueId", "UniqueId"),
    1: ("/api/v1/Credit/PPM/GetById", "uniqueId", "UniqueId"),
    2: ("/api/v1/Credit/CustomerGrouped/GetById", "id", "UniqueId"),
    3: ("/api/v1/Credit/GetById", "uniqueId", "UniqueId"),
}


class SalesDocumentStream(JoblogicStream):
    """Invoices or credits: search rows enriched with their lines."""

    primary_keys = ["UniqueId"]
    replication_key = None
    detail_endpoints: dict[int, tuple[str, str, str]] = {}
    schema = th.PropertiesList(*DOCUMENT_PROPERTIES).to_dict()

    @override
    def post_process(self, row: dict, context: dict | None = None) -> dict | None:
        path, param, field = self.detail_endpoints[row["Type"]]
        detail = self.request_json("GET", path, {param: row[field]})
        lines = [detail["Line"]] if detail.get("Line") else []
        for key in ("Lines", "JobLines", "AdditionalLines"):
            lines += detail.get(key) or []
        for key in ("Terms", "Notes", "CustomerUniqueId", "InvoiceUniqueId", "CreditNumber"):
            if detail.get(key) is not None:
                row[key] = detail[key]
        row["Lines"] = [normalize_line(line) for line in lines]
        return row


class InvoicesStream(SalesDocumentStream):
    name = "invoices"
    path = "/api/v1/Invoice/getall"
    detail_endpoints = INVOICE_DETAIL
    search_body = {
        "IncludeStandardInvoices": True,
        "IncludePPMInvoices": True,
        "IncludeCGroupInvoices": True,
        "IncludeSORInvoices": True,
        "GetSummary": True,
    }


class CreditsStream(SalesDocumentStream):
    name = "credits"
    path = "/api/v1/Credit/getall"
    detail_endpoints = CREDIT_DETAIL
    search_body = {
        "IncludeStandardCredits": True,
        "IncludePPMCredits": True,
        "IncludeCGroupCredits": True,
        "IncludeSORCredits": True,
        "GetSummary": True,
    }


class PurchaseOrdersStream(JoblogicStream):
    """Purchase orders; parent of supplier invoices."""

    name = "purchase_orders"
    path = "/api/v1/PurchaseOrder/getall"
    primary_keys = ["Id"]
    replication_key = None

    schema = th.PropertiesList(
        *props("Id", "PONumber", "JobId", "SupplierId", "AccountNumber", "Status"),
        th.Property("DateRaised", D),
        th.Property("EstimatedDeliveryDate", D),
        *props("DeliveryAddressType", "DeliveryName", "DeliveryAddress", "DeliveryPostcode"),
        *props("CustomReference", "ResolvedReason"),
        th.Property(
            "Lines",
            th.ArrayType(
                th.ObjectType(
                    *props("Id", "Description", "Number", "NominalCode", "TaxCodeUniqueId"),
                    *props("Quantity", "PricePerUnit", "Discount", "TaxRateValue", kind=N),
                    *props("TotalExcludingVat", "TotalVatAmount", kind=N),
                    th.Property("IsDelivered", B),
                )
            ),
        ),
    ).to_dict()

    @property
    def search_body(self) -> dict:
        # The search rejects requests without DateRaised (the earliest date raised).
        return {"IncludeInactive": True, "DateRaised": self.config.get("start_date")}

    @override
    def get_child_context(self, record: dict, context: dict | None) -> dict:
        return {"purchase_order_id": record["Id"], "supplier_id": record["SupplierId"]}


class SupplierInvoicesStream(JoblogicStream):
    """Supplier invoices and credit notes recorded against a purchase order."""

    name = "supplier_invoices"
    path = "/api/v1/purchaseorder/getsupplierinvoicebypurchaseorderid"
    parent_stream_type = PurchaseOrdersStream
    primary_keys = ["Id"]
    replication_key = None
    records_jsonpath = "$.SupplierInvoices[*]"

    schema = th.PropertiesList(
        *props("Id", "PurchaseOrderId", "SupplierId", "SupplierInvoiceType"),
        *props("InvoiceNumber", "CustomReference"),
        th.Property("InvoiceDate", D),
        th.Property(
            "Lines",
            th.ArrayType(
                th.ObjectType(
                    *props("Id", "Description", "NominalCode", "PurchaseOrderLineId"),
                    *props("Quantity", "PricePerUnit", "TaxRate", "Discount", kind=N),
                    *props("TotalExcludingVatAndDiscount", "TotalExcludingVat", kind=N),
                    *props("TotalIncludingVat", "TotalVatAmount", kind=N),
                )
            ),
        ),
    ).to_dict()

    @override
    def get_url_params(self, context: dict | None, next_page_token: Any | None) -> dict:
        return {
            "tenantId": self.config["tenant_id"],
            "purchaseOrderId": context["purchase_order_id"],
        }

    @override
    def prepare_request_payload(self, context, next_page_token) -> dict | None:
        return None

    @override
    def get_next_page_token(self, response, previous_token) -> Any | None:
        return None

    @override
    def post_process(self, row: dict, context: dict | None = None) -> dict | None:
        row["SupplierId"] = context["supplier_id"]
        return row
