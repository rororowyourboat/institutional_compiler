private import Institutional::*;
private import ScalarValues::*;

part def ReleaseManager :> Role {
    attribute :>> label = "Release manager";
}

part def TestReport :> EvidenceSource {
    attribute :>> sourceId = "ci-report";
    attribute failedTests : Integer;
    attribute executedTests : Integer;
}

part def Deploy :> Decision {
    attribute :>> purpose = "Release the candidate build";
    ref part :>> owner : ReleaseManager;
    constraint def TestGate :> Guard {
        in failedTests : Integer;
        in executedTests : Integer;
        executedTests > 0 and failedTests == 0
    }
}
