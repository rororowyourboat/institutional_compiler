private import ScalarValues::*;
private import Institutional::*;
private import Lifecycle::*;

part def Buyer :> Role {
    attribute :>> label = "Procurement";
}
part def Finance :> Role {
    attribute :>> label = "Finance controller";
}
part def Requisition :> EvidenceSource {
    attribute :>> sourceId = "request";
    attribute amountUSD : Integer;
    attribute urgent : Integer;
    attribute vendorBlocked : Integer;
}

part def Purchase :> Decision {
    ref part :>> owner : Buyer;
    attribute :>> purpose = "Place the purchase order";
    constraint def RoutineLimit :> Guard {
        in amountUSD : Integer;
        amountUSD > 0 and amountUSD <= 1000
    }
    constraint def IneligibleVendor :> Prohibition {
        in vendorBlocked : Integer;
        vendorBlocked != 0
    }
}
part def EmergencyReview :> Decision {
    ref part :>> owner : Finance;
    attribute :>> purpose = "Allow an urgent purchase above the routine limit for one day";
    constraint def EmergencyLimit :> Guard {
        in amountUSD : Integer;
        in urgent : Integer;
        urgent == 1 and amountUSD > 1000 and amountUSD <= 1500
    }
}
part def UrgentPurchase :> ExceptionPermit {
    ref part :>> subjectDecision : Purchase;
    ref part :>> authorization : EmergencyReview;
    attribute :>> guardName = "RoutineLimit";
}
part def ControllerSeat :> Mandate {
    ref part :>> subjectDecision : EmergencyReview;
    attribute :>> quorum = 1;
    attribute :>> validDays = 1;
    attribute :>> maxAgeDays = 3;
}
part def BuyerSeat :> Mandate {
    ref part :>> subjectDecision : Purchase;
    attribute :>> quorum = 1;
    attribute :>> validDays = 3;
    attribute :>> maxAgeDays = 3;
}
