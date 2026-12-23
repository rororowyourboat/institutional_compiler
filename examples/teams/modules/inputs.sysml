part def Schedule :> EvidenceSource {
    attribute :>> sourceId = "schedule";
    attribute freezeActive : Integer;
    attribute staffedWindow : Integer;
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
