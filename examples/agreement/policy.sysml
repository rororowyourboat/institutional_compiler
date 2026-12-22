private import ScalarValues::*;
private import Institutional::*;
private import Lifecycle::*;

part def Counsel :> Role {
    attribute :>> label = "Legal counsel";
}
part def Register :> EvidenceSource {
    attribute :>> sourceId = "agreement-register";
    attribute effectiveAgreement : String;
}
part def ExecutedCopy :> EvidenceSource {
    attribute :>> sourceId = "signed-copy";
    attribute documentID : String;
    attribute signedByBoth : Boolean;
}
part def RelyOnAgreement :> Decision {
    ref part :>> owner : Counsel;
    attribute :>> purpose = "Use the recorded agreement for a supplier order";
    constraint def CorrectRevision :> Guard {
        in effectiveAgreement : String;
        in documentID : String;
        effectiveAgreement == documentID
    }
    constraint def BothParties :> Claim {
        in signedByBoth : Boolean;
        signedByBoth == true
    }
}
part def LegalSeat :> Mandate {
    ref part :>> subjectDecision : RelyOnAgreement;
    attribute :>> quorum = 1;
    attribute :>> validDays = 14;
    attribute :>> maxAgeDays = 7;
}
