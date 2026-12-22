private import ScalarValues::*;
private import Institutional::*;
private import Lifecycle::*;
private import Organization::*;

part def Engineering :> Team {
    attribute :>> label = "Engineering";
    constraint def Freeze :> Prohibition {
        doc /* Engineering change policy, section 2. Wait for the freeze to end. */
        in freezeActive : Integer;
        freezeActive != 0
    }
}

part def Payments :> Team {
    attribute :>> label = "Payments";
    ref part parent : Engineering;
    constraint def TwoOnCall :> Capability {
        in onCallCount : Integer;
        onCallCount >= 2
    }
    constraint def PreferSecondLook :> Convention {
        doc /* Ask for two peer reviews on Fridays because weekend support is limited.
               Payments working agreement, section 4. */
        in friday : Integer;
        in peerReviews : Integer;
        friday == 0 or peerReviews >= 2
    }
}

part def ReleaseLead :> TeamRole {
    attribute :>> label = "Payments release lead";
    ref part :>> team : Payments;
}

part def Schedule :> EvidenceSource {
    attribute :>> sourceId = "schedule";
    attribute freezeActive : Integer;
    attribute onCallCount : Integer;
}
part def ReviewNotes :> EvidenceSource {
    attribute :>> sourceId = "review-notes";
    attribute friday : Integer;
    attribute peerReviews : Integer;
}
part def Build :> EvidenceSource {
    attribute :>> sourceId = "build";
    attribute testsPassed : Integer;
}

part def Ship :> Decision {
    doc /* The release lead is accountable for customer-facing payments changes. */
    ref part :>> owner : ReleaseLead;
    attribute :>> purpose = "Release a payments change";
    constraint def BuildPassed :> Guard {
        in testsPassed : Integer;
        testsPassed > 0
    }
}
part def ReleaseSeat :> Mandate {
    ref part :>> subjectDecision : Ship;
    attribute :>> quorum = 1;
    attribute :>> validDays = 4;
    attribute :>> maxAgeDays = 4;
}
