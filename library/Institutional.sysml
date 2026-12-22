package Institutional {
    private import ScalarValues::*;

    abstract part def Role {
        attribute label : String;
    }

    abstract part def EvidenceSource {
        attribute sourceId : String;
    }

    abstract part def Decision {
        attribute purpose : String;
        ref part owner : Role;
    }

    // A premise about the world on which the decision relies.
    abstract constraint def Assumption;

    // A policy limit or invariant that the proposal must satisfy.
    abstract constraint def Guard;
}
