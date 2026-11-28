// =============================================================================
// Project 26: Supplier Delivery Performance Dashboard
// Power Query M Script (FACT_PO_LINES loader from cleaned CSV)
// Replace FolderPath parameter with your local path to `data/cleaned/`
// =============================================================================
let
    FolderPath = "C:\Users\gupta\Desktop\HCL Project\data\cleaned\",
    Source = Csv.Document(
        File.Contents(FolderPath & "fact_po_lines.csv"),
        [Delimiter = ",", Columns = 31, Encoding = 65001, QuoteStyle = QuoteStyle.Csv]
    ),
    PromotedHeaders = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    TypedTable = Table.TransformColumnTypes(
        PromotedHeaders,
        {
            {"po_line_key", Int64.Type},
            {"po_number", type text},
            {"po_line_number", Int64.Type},
            {"supplier_id", Int64.Type},
            {"product_id", Int64.Type},
            {"warehouse_id", Int64.Type},
            {"order_date_key", Int64.Type},
            {"promised_date_key", Int64.Type},
            {"actual_delivery_date_key", Int64.Type},
            {"order_date", type date},
            {"promised_date", type date},
            {"actual_delivery_date", type date},
            {"ordered_qty", Int64.Type},
            {"delivered_qty", Int64.Type},
            {"unit_price", type number},
            {"order_value", type number},
            {"delivered_value", type number},
            {"po_status", type text},
            {"shipment_count", Int64.Type},
            {"is_split_shipment", Int64.Type},
            {"is_short_shipped", Int64.Type},
            {"is_partial_shipment", Int64.Type},
            {"is_due_for_otif", Int64.Type},
            {"is_on_time", Int64.Type},
            {"is_in_full", Int64.Type},
            {"is_otif", Int64.Type},
            {"is_early", Int64.Type},
            {"is_late", Int64.Type},
            {"delivery_variance_days", Int64.Type},
            {"actual_lead_time_days", Int64.Type},
            {"delivery_timing_bucket", type text}
        }
    )
in
    TypedTable
