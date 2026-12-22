package Organization {
    private import Institutional::*;
    private import ScalarValues::*;

    abstract part def Team {
        attribute label : String;
    }

    abstract part def TeamRole :> Role {
        ref part team : Team;
    }

    // Advisory predicates have no power to grant or block authorization.
    abstract constraint def Convention;

    // Each approving actor must explain any known departure from this predicate.
    abstract constraint def ComplyOrExplain;
}
