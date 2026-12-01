"""Segment and element names for the X12 004010 warehouse layout that x12val reads.

Covers every segment in x12val.validator.SEGMENT_SPECS, the ISA/GS/ST/SE/GE/IEA envelope,
and the other segments the synthetic samples use.
"""

UNKNOWN = "(not in dictionary)"
UOM = "Unit or Basis for Measurement Code"
UPC = "U.P.C. Case Code"
QUAL = "Product/Service ID Qualifier"
PID = "Product/Service ID"

SEGMENTS = {
    "ISA": ("Interchange Control Header", {
        1: "Authorization Information Qualifier", 2: "Authorization Information",
        3: "Security Information Qualifier", 4: "Security Information",
        5: "Interchange ID Qualifier (sender)", 6: "Interchange Sender ID",
        7: "Interchange ID Qualifier (receiver)", 8: "Interchange Receiver ID",
        9: "Interchange Date", 10: "Interchange Time", 11: "Interchange Control Standards Identifier",
        12: "Interchange Control Version Number", 13: "Interchange Control Number",
        14: "Acknowledgment Requested", 15: "Usage Indicator", 16: "Component Element Separator"}),
    "GS": ("Functional Group Header", {
        1: "Functional Identifier Code", 2: "Application Sender's Code", 3: "Application Receiver's Code",
        4: "Date", 5: "Time", 6: "Group Control Number", 7: "Responsible Agency Code",
        8: "Version / Release / Industry Identifier Code"}),
    "ST": ("Transaction Set Header", {1: "Transaction Set Identifier Code", 2: "Transaction Set Control Number"}),
    "SE": ("Transaction Set Trailer", {1: "Number of Included Segments", 2: "Transaction Set Control Number"}),
    "GE": ("Functional Group Trailer", {1: "Number of Transaction Sets Included", 2: "Group Control Number"}),
    "IEA": ("Interchange Control Trailer", {1: "Number of Included Functional Groups",
                                            2: "Interchange Control Number"}),
    "N1": ("Name", {1: "Entity Identifier Code", 2: "Name", 3: "Identification Code Qualifier",
                    4: "Identification Code"}),
    "N3": ("Address Information", {1: "Address Information", 2: "Address Information"}),
    "N4": ("Geographic Location", {1: "City Name", 2: "State or Province Code", 3: "Postal Code",
                                   4: "Country Code"}),
    "N9": ("Reference Identification", {1: "Reference Identification Qualifier", 2: "Reference Identification"}),
    "G62": ("Date/Time", {1: "Date Qualifier", 2: "Date", 3: "Time Qualifier", 4: "Time"}),
    "LX": ("Assigned Number", {1: "Assigned Number"}),
    "W05": ("Shipping Order Identification", {
        1: "Order Status Code", 2: "Depositor Order Number", 3: "Purchase Order Number",
        4: "Link Sequence Number", 5: "Master Reference (Link) Number", 6: "Transaction Type Code",
        7: "Action Code"}),
    "W01": ("Line Item Detail - Warehouse", {
        1: "Quantity Ordered", 2: UOM, 3: UPC, 4: QUAL, 5: PID, 6: QUAL, 7: PID, 8: "Freight Class Code"}),
    "W76": ("Total Shipping Order", {1: "Quantity Ordered", 2: "Weight", 3: UOM, 4: "Volume", 5: UOM}),
    "W06": ("Warehouse Shipment Identification", {
        1: "Reporting Code", 2: "Depositor Order Number", 3: "Date", 4: "Shipment Identification Number",
        5: "Agent Shipment ID Number", 6: "Purchase Order Number"}),
    "W27": ("Carrier Detail", {1: "Transportation Method/Type Code", 2: "Standard Carrier Alpha Code",
                               3: "Routing", 4: "Shipment Method of Payment"}),
    "W12": ("Warehouse Item Detail", {
        1: "Shipment/Order Status Code", 2: "Quantity Ordered", 3: "Number of Units Shipped",
        4: "Quantity Difference", 5: UOM, 6: UPC, 7: QUAL, 8: PID, 9: "Warehouse Lot Number"}),
    "W03": ("Total Shipment Information", {1: "Number of Units Shipped", 2: "Weight", 3: UOM}),
    "BIA": ("Beginning Segment for Inventory Inquiry/Advice", {
        1: "Transaction Set Purpose Code", 2: "Report Type Code", 3: "Reference Identification",
        4: "Date", 5: "Time"}),
    "LIN": ("Item Identification", {1: "Assigned Identification", 2: QUAL, 3: PID, 4: QUAL, 5: PID}),
    "QTY": ("Quantity", {1: "Quantity Qualifier", 2: "Quantity", 3: "Composite Unit of Measure"}),
    "CTT": ("Transaction Totals", {1: "Number of Line Items", 2: "Hash Total"}),
    "W15": ("Warehouse Adjustment Identification", {1: "Date", 2: "Adjustment Number",
                                                    3: "Adjustment Number (previous)"}),
    "W19": ("Warehouse Adjustment Item Detail", {
        1: "Quantity or Status Adjustment Reason Code", 2: "Credit/Debit Quantity", 3: UOM, 4: UPC,
        5: QUAL, 6: PID}),
    "BSN": ("Beginning Segment for Ship Notice", {
        1: "Transaction Set Purpose Code", 2: "Shipment Identification", 3: "Date", 4: "Time",
        5: "Hierarchical Structure Code"}),
    "HL": ("Hierarchical Level", {1: "Hierarchical ID Number", 2: "Hierarchical Parent ID Number",
                                  3: "Hierarchical Level Code", 4: "Hierarchical Child Code"}),
    "TD1": ("Carrier Details (Quantity and Weight)", {1: "Packaging Code", 2: "Lading Quantity"}),
    "PRF": ("Purchase Order Reference", {1: "Purchase Order Number"}),
    "SN1": ("Item Detail (Shipment)", {1: "Assigned Identification", 2: "Number of Units Shipped", 3: UOM}),
    "W17": ("Warehouse Receipt Identification", {1: "Reporting Code", 2: "Date",
                                                 3: "Warehouse Receipt Number", 4: "Depositor Order Number"}),
    "W07": ("Item Detail For Stock Receipt", {1: "Quantity Received", 2: UOM, 3: UPC, 4: QUAL, 5: PID}),
    "W14": ("Total Receipt Information", {1: "Quantity Received"}),
}


def describe(seg_id, elements):
    """Return (segment name, [{"ref", "name", "value"}]) for one segment.

    elements[0] is the segment ID, as in x12val.parser.Segment. An unknown segment gets
    the name "(not in dictionary)" and its elements carry their ref as the name.
    """
    name, names = SEGMENTS.get(seg_id, (UNKNOWN, None))
    rows = []
    for p, value in enumerate(elements[1:], 1):
        ref = f"{seg_id}{p:02d}"
        rows.append({"ref": ref, "name": names.get(p, UNKNOWN) if names else ref, "value": value})
    return name, rows
