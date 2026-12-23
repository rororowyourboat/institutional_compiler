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
