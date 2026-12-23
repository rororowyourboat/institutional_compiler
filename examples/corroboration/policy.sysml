private import Institutional::*;
private import Lifecycle::*;
private import Assurance::*;
private import ScalarValues::*;

part def Analyst :> Role {
    attribute :>> label = "Demand analyst";
}
part def VendorSurvey :> EvidenceSource {
    attribute :>> sourceId = "industry-survey";
    attribute estimatedSales : Integer;
}
part def InternalReview :> EvidenceSource {
    attribute :>> sourceId = "analyst-report";
    attribute reviewedSales : Integer;
}
part def AcceptEstimate :> Decision {
    ref part :>> owner : Analyst;
    attribute :>> purpose = "Accept two corroborating sales estimates for planning";
    constraint def Agree :> Corroboration {
        doc /* Require distinct declared origins and agreement within ten units. */
        in estimatedSales : Integer;
        in reviewedSales : Integer;
        estimatedSales >= 0 and reviewedSales >= 0 and
            estimatedSales - reviewedSales <= 10 and reviewedSales - estimatedSales <= 10
    }
}
part def AnalystSeat :> Mandate {
    ref part :>> subjectDecision : AcceptEstimate;
    attribute :>> quorum = 1;
    attribute :>> validDays = 3;
    attribute :>> maxAgeDays = 5;
}
