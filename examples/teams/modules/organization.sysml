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
    constraint def DaytimeRelease :> ComplyOrExplain {
        doc /* Release during staffed hours or document why the change cannot wait. */
        in staffedWindow : Integer;
        staffedWindow == 1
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
