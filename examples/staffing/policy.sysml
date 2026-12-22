private import ScalarValues::*;
private import Institutional::*;
private import Lifecycle::*;

part def ServiceLead :> Role {
    attribute :>> label = "Service lead";
}
part def AuditLead :> Role {
    attribute :>> label = "Audit lead";
}
part def Roster :> EvidenceSource {
    attribute :>> sourceId = "weekly-roster";
    attribute auditHours : Integer;
    attribute supportHours : Integer;
    attribute staffedHours : Integer;
}

part def SharedTeam :> ResourcePool {
    constraint def NoDoubleBooking :> ResourceLimit {
        in supportHours : Integer;
        in auditHours : Integer;
        in staffedHours : Integer;
        supportHours >= 0 and auditHours >= 0 and staffedHours >= 0 and
            supportHours <= staffedHours - auditHours
    }
}

part def Support :> Decision {
    attribute :>> purpose = "Schedule customer coverage";
    ref part :>> owner : ServiceLead;
    ref part staff : SharedTeam;
    constraint def Coverage :> Capability {
        in supportHours : Integer;
        supportHours >= 20
    }
}
part def Audit :> Decision {
    attribute :>> purpose = "Allocate an independent review";
    ref part :>> owner : AuditLead;
    ref part staff : SharedTeam;
    constraint def Minimum :> Guard {
        in auditHours : Integer;
        auditHours >= 8
    }
}
part def SupportSeat :> Mandate {
    ref part :>> subjectDecision : Support;
    attribute :>> quorum = 1;
    attribute :>> validDays = 7;
    attribute :>> maxAgeDays = 7;
}
part def AuditSeat :> Mandate {
    ref part :>> subjectDecision : Audit;
    attribute :>> quorum = 1;
    attribute :>> validDays = 7;
    attribute :>> maxAgeDays = 7;
}
