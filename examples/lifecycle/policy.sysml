private import ScalarValues::*;
private import Institutional::*;
private import Lifecycle::*;

part def Board :> Role {
    attribute :>> label = "Release board";
}
part def Operations :> Role {
    attribute :>> label = "Service operations";
}

part def Pipeline :> EvidenceSource {
    attribute :>> sourceId = "ci";
    attribute passedTests : Integer;
    attribute failedTests : Integer;
}
part def ServiceDesk :> EvidenceSource {
    attribute :>> sourceId = "service-desk";
    attribute criticalIncidents : Integer;
    attribute freezeActive : Integer;
    attribute onCallEngineers : Integer;
    attribute availableSlots : Integer;
    attribute requestedSlots : Integer;
}
part def Monitoring :> EvidenceSource {
    attribute :>> sourceId = "telemetry";
    attribute healthyMinutes : Integer;
}

part def Deploy :> Decision {
    attribute :>> purpose = "Authorize the production rollout";
    ref part :>> owner : Board;
    constraint def TestsPassed :> Claim {
        in passedTests : Integer;
        in failedTests : Integer;
        passedTests > 0 and failedTests == 0
    }
    constraint def Incident :> Counterevidence {
        in criticalIncidents : Integer;
        criticalIncidents != 0
    }
    constraint def Freeze :> Prohibition {
        in freezeActive : Integer;
        freezeActive != 0
    }
    constraint def Coverage :> Capability {
        in onCallEngineers : Integer;
        onCallEngineers >= 2
    }
    constraint def Capacity :> ResourceLimit {
        in requestedSlots : Integer;
        in availableSlots : Integer;
        requestedSlots > 0 and requestedSlots <= availableSlots
    }
}

part def ReleaseMandate :> Mandate {
    ref part :>> subjectDecision : Deploy;
    attribute :>> quorum = 2;
    attribute :>> validDays = 7;
    attribute :>> maxAgeDays = 5;
}

part def VerifyRollout :> Obligation {
    ref part :>> triggerDecision : Deploy;
    ref part :>> responsible : Operations;
    attribute :>> task = "Confirm thirty healthy minutes after rollout";
    attribute :>> dueDays = 1;
    constraint def Healthy :> Completion {
        in healthyMinutes : Integer;
        healthyMinutes >= 30
    }
}
