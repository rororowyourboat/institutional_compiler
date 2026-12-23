package Lifecycle {
    private import ScalarValues::*;
    private import Institutional::*;

    // All decisions in a lifecycle policy need exactly one mandate.
    abstract part def Mandate {
        ref part subjectDecision : Decision;
        attribute quorum : Integer;
        attribute validDays : Integer;
        attribute maxAgeDays : Integer;
    }

    abstract part def Obligation {
        ref part triggerDecision : Decision;
        ref part responsible : Role;
        attribute dueDays : Integer;
        attribute task : String;
    }

    // Every referencing decision must satisfy the same aggregate capacity rules.
    abstract part def ResourcePool;

    // Only a failed Guard can use a named permit.
    abstract part def ExceptionPermit {
        ref part subjectDecision : Decision;
        ref part authorization : Decision;
        attribute guardName : String;
    }

    abstract constraint def Claim;
    abstract constraint def Counterevidence;
    abstract constraint def Prohibition;
    abstract constraint def Capability;
    abstract constraint def ResourceLimit;
    abstract constraint def Completion;
}
