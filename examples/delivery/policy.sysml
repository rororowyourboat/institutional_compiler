private import ScalarValues::*;
private import Institutional::*;
private import Lifecycle::*;
private import Organization::*;

part def Purchasing :> Team {
    attribute :>> label = "Purchasing";
    constraint def QualifiedVendor :> Guard {
        in vendorApproved : Integer;
        vendorApproved == 1
    }
}

part def Buyer :> TeamRole {
    attribute :>> label = "Buyer";
    ref part :>> team : Purchasing;
}
part def Warehouse :> Role {
    attribute :>> label = "Warehouse lead";
}
part def Finance :> Role {
    attribute :>> label = "Accounts payable";
}

part def Order :> EvidenceSource {
    attribute :>> sourceId = "purchase-order";
    attribute orderTotalUSD : Integer;
    attribute budgetUSD : Integer;
    attribute vendorApproved : Integer;
}
part def DeliveryNote :> EvidenceSource {
    attribute :>> sourceId = "warehouse-log";
    attribute acceptedInFull : Integer;
}
part def Invoice :> EvidenceSource {
    attribute :>> sourceId = "invoice";
    attribute invoiceUSD : Integer;
}

part def PlaceOrder :> Decision {
    ref part :>> owner : Buyer;
    attribute :>> purpose = "Authorize an order against the purchasing budget";
    constraint def AvailableFunds :> ResourceLimit {
        in orderTotalUSD : Integer;
        in budgetUSD : Integer;
        orderTotalUSD > 0 and orderTotalUSD <= budgetUSD
    }
}
part def CheckDelivery :> Obligation {
    ref part :>> triggerDecision : PlaceOrder;
    ref part :>> responsible : Warehouse;
    attribute :>> task = "Record acceptance of all ordered items";
    attribute :>> dueDays = 3;
    constraint def Accepted :> Completion {
        in acceptedInFull : Integer;
        acceptedInFull == 1
    }
}

part def PayInvoice :> Decision {
    doc /* A current order alone cannot establish delivery. */
    ref part :>> owner : Finance;
    ref part receipt : CheckDelivery;
    attribute :>> purpose = "Authorize payment for accepted goods";
    constraint def MatchOrder :> Guard {
        in orderTotalUSD : Integer;
        in invoiceUSD : Integer;
        invoiceUSD == orderTotalUSD
    }
}

part def SpendingAuthority :> Mandate {
    ref part :>> subjectDecision : PlaceOrder;
    attribute :>> quorum = 1;
    attribute :>> validDays = 14;
    attribute :>> maxAgeDays = 14;
}
part def PaymentAuthority :> Mandate {
    ref part :>> subjectDecision : PayInvoice;
    attribute :>> quorum = 1;
    attribute :>> validDays = 7;
    attribute :>> maxAgeDays = 14;
}
