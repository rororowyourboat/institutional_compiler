private import ScalarValues::*;

part def Financing {
    attribute purpose : String = "Keep the credit facility available";
    attribute reviewer : String = "Treasury";
    constraint def RateLimit {
        in borrowingRateBps : Integer;
        borrowingRateBps <= 800
    }
}

part def Expansion {
    attribute purpose : String = "Authorize the capacity expansion";
    attribute reviewer : String = "Investment committee";
    ref part facility : Financing;
    constraint def DemandFloor {
        in demandGrowthPct : Integer;
        demandGrowthPct >= 15
    }
    constraint def Capacity {
        in feasibleUnits : Integer;
        in plannedUnits : Integer;
        plannedUnits > 0 and plannedUnits <= feasibleUnits
    }
}

part def Hiring {
    attribute purpose : String = "Open roles for the expansion";
    attribute reviewer : String = "People operations";
    ref part project : Expansion;
    constraint def Headcount {
        in requestedHires : Integer;
        in fundedHires : Integer;
        requestedHires >= 0 and requestedHires <= fundedHires
    }
}
