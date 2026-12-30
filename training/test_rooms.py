import numpy as np

import rooms


def test_every_home_has_what_is_hard_for_the_robot():
    for number in range(12):
        home = rooms.make_home(number)
        assert home.things == rooms.make_home(number).things
        kinds = {thing.kind for thing in home.things}
        assert {"wall corner", "doorway", "glass door", "sofa", "bed", "rug", "cable"} <= kinds
        rug, again = (
            next(thing for thing in one.things if thing.kind == "rug")
            for one in (home, rooms.make_home(number, rugs=0.01))
        )
        assert 0.006 <= 2 * rug.half[2] <= 0.012 and again.half[2] == again.at[2] == 0.005
        *same, sill = rooms.make_home(number, sills=0.008).things
        assert same == home.things and sill.kind == "sill" and 0.35 <= sill.half[1] <= 0.45
        x, y, _ = home.start
        assert home.free(x, y, 0.3, 0.3, 0)
    assert rooms.make_home(1).things != rooms.make_home(2).things


def test_the_person_walks_but_not_onto_the_robot():
    home = rooms.make_home(5)
    person = rooms.Stroll(home, 0)
    robot, closest, places = np.array(home.start), 9.0, []
    for _ in range(60 * 50):
        person.tick(0.02, robot)
        places.append(person.feet[0][:2].copy())
        closest = min(closest, *(np.hypot(*(foot - robot)[:2]) for foot in person.feet))
    assert np.ptp(places, axis=0).max() > 1
    assert closest > person.KEEP_OFF - 0.01
