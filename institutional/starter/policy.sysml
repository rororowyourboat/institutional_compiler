private import ScalarValues::*;
private import Institutional::*;
private import Lifecycle::*;

part def Manager :> Role {
    attribute :>> label = "Team manager";
}

part def Budget :> EvidenceSource {
    attribute :>> sourceId = "ledger";
    attribute requestedUSD : Integer;
    attribute availableUSD : Integer;
}

part def Spend :> Decision {
    attribute :>> purpose = "Authorize a team expense";
    ref part :>> owner : Manager;
    constraint def WithinBudget :> ResourceLimit {
        in requestedUSD : Integer;
        in availableUSD : Integer;
        requestedUSD > 0 and requestedUSD <= availableUSD
    }
}

part def SignOff :> Mandate {
    ref part :>> subjectDecision : Spend;
    attribute :>> quorum = 1;
    attribute :>> validDays = 7;
    attribute :>> maxAgeDays = 3;
}
