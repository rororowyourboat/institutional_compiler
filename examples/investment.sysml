private import Institutional::*;
private import ScalarValues::*;

part def Treasury :> Role {
    attribute :>> label = "Treasury";
}

part def InvestmentCommittee :> Role {
    attribute :>> label = "Investment committee";
}

part def PeopleOperations :> Role {
    attribute :>> label = "People operations";
}

part def LoanTerms :> EvidenceSource {
    attribute :>> sourceId = "loan-terms";
    attribute borrowingRateBps : Integer;
}

part def DemandForecast :> EvidenceSource {
    attribute :>> sourceId = "demand-forecast";
    attribute demandGrowthPct : Integer;
}

part def CapacityStudy :> EvidenceSource {
    attribute :>> sourceId = "capacity-study";
    attribute feasibleUnits : Integer;
}

part def CapitalPlan :> EvidenceSource {
    attribute :>> sourceId = "capital-plan";
    attribute plannedUnits : Integer;
}

part def HiringRequest :> EvidenceSource {
    attribute :>> sourceId = "hiring-request";
    attribute requestedHires : Integer;
}

part def Budget :> EvidenceSource {
    attribute :>> sourceId = "budget";
    attribute fundedHires : Integer;
}

part def Financing :> Decision {
    attribute :>> purpose = "Keep the credit facility available";
    ref part :>> owner : Treasury;
    constraint def RateLimit :> Guard {
        in borrowingRateBps : Integer;
        borrowingRateBps <= 800
    }
}

part def Expansion :> Decision {
    attribute :>> purpose = "Authorize the capacity expansion";
    ref part :>> owner : InvestmentCommittee;
    ref part facility : Financing;
    constraint def DemandFloor :> Assumption {
        in demandGrowthPct : Integer;
        demandGrowthPct >= 15
    }
    constraint def Capacity :> Guard {
        in feasibleUnits : Integer;
        in plannedUnits : Integer;
        plannedUnits > 0 and plannedUnits <= feasibleUnits
    }
}

part def Hiring :> Decision {
    attribute :>> purpose = "Open roles for the expansion";
    ref part :>> owner : PeopleOperations;
    ref part project : Expansion;
    constraint def Headcount :> Guard {
        in requestedHires : Integer;
        in fundedHires : Integer;
        requestedHires >= 0 and requestedHires <= fundedHires
    }
}
