"""The page in a real browser. Needs `uv run playwright install chromium` once, and a built page."""

import json
import queue
import socket
import threading
import time

import pytest
from playwright.sync_api import expect, sync_playwright

from conftest import wait_for
from messages import FROM_ROBOT, TO_ROBOT, check
from simulated import SimulatedRobot, stand_at

PHONE = {"viewport": {"width": 390, "height": 664}, "has_touch": True, "is_mobile": True}


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        yield browser
        browser.close()


@pytest.fixture
def visit(browser):
    """visit(url) opens a page in a window of its own, and checks everything it says and hears."""
    windows, problems = [], []

    def message(allowed):
        def heard(text):
            try:
                said.add(check(json.loads(text), allowed)["type"])
            except ValueError as error:
                problems.append(f"{error}: {text}")

        return heard

    def listen(socket):
        socket.on("framesent", message(TO_ROBOT))
        socket.on("framereceived", message(FROM_ROBOT))

    def open_page(url, **options):
        windows.append(browser.new_context(**options))
        page = windows[-1].new_page()
        page.on("websocket", listen)
        page.on("pageerror", lambda error: problems.append(str(error)))
        page.on("request", lambda request: request.url.startswith(url) or problems.append(request.url))
        page.goto(url)
        expect(page.locator("#doing")).to_have_text("Standing")
        return page

    open_page.said = said = set()
    yield open_page
    for window in windows:
        window.close()
    assert not problems


def start_driving(page):
    page.get_by_role("button", name="Drive", exact=True).click()
    expect(page.locator("#main")).to_be_hidden()


def pictures(page):
    return page.locator("video").evaluate("video => video.getVideoPlaybackQuality().totalVideoFrames")


def walks(robot):
    return lambda: any(robot.walk)


def stands(robot):
    return lambda: not any(robot.walk)


def test_keys_walk_turn_and_look(running, visit):
    robot = (server := running()).robot
    page = visit(server.url)
    page.keyboard.down("w")
    page.wait_for_timeout(300)
    assert stands(robot)()  # nobody asked to drive yet
    page.keyboard.up("w")

    start_driving(page)
    page.keyboard.down("w")
    page.keyboard.down("ArrowLeft")
    wait_for(lambda: robot.walk[0] > 0.25 and robot.walk[2] > 0.7)
    page.keyboard.up("w")
    page.keyboard.up("ArrowLeft")
    assert wait_for(stands(robot)) < 0.6

    page.keyboard.down("j")
    wait_for(lambda: robot.head[1] > 0.5)
    page.keyboard.up("j")
    expect(page.locator("#ahead")).to_be_visible()
    page.get_by_role("button", name="Look ahead").click()
    wait_for(lambda: abs(robot.head[1]) < 0.01)


def test_space_always_stops(running, visit):
    robot = (server := running()).robot
    page = visit(server.url)
    start_driving(page)
    page.keyboard.down("w")
    wait_for(walks(robot))
    page.locator("#facing").focus()  # space must not press this instead
    page.keyboard.press("Space")
    wait_for(lambda: robot.held)
    page.wait_for_timeout(300)
    assert robot.held

    page.keyboard.up("w")
    page.get_by_role("button", name="Carry on").click()
    wait_for(lambda: not robot.held)
    page.keyboard.down("w")
    wait_for(walks(robot))


def test_the_stop_button_stops_as_soon_as_it_is_touched(running, visit):
    robot = (server := running()).robot
    page = visit(server.url)
    page.locator("#stop").hover()
    page.mouse.down()
    wait_for(lambda: robot.held)


@pytest.mark.parametrize("how", ["blur", "pagehide", "hidden", "close"])
def test_stops_when_the_page_goes_away(running, visit, how):
    robot = (server := running()).robot
    page = visit(server.url)
    start_driving(page)
    page.keyboard.down("w")
    wait_for(walks(robot))
    if how == "close":
        page.close()
    elif how == "hidden":
        page.evaluate(
            "Object.defineProperty(document, 'hidden', {value: true});"
            "document.dispatchEvent(new Event('visibilitychange'))"
        )
    else:
        page.evaluate(f"dispatchEvent(new Event('{how}'))")
    assert wait_for(stands(robot)) < 0.8  # 0.3 s of silence, then it brakes


class Wire:
    """Stands between the page and the robot, and can go dead without telling either."""

    def __init__(self, port):
        self.port, self.dead = port, False
        self.listener = socket.create_server(("127.0.0.1", 0))
        self.url = f"http://localhost:{self.listener.getsockname()[1]}"
        threading.Thread(target=self.accept, daemon=True).start()

    def accept(self):
        while True:
            try:
                page = self.listener.accept()[0]
            except OSError:
                return
            robot = socket.create_connection(("127.0.0.1", self.port))
            for ends in ((page, robot), (robot, page)):
                threading.Thread(target=self.carry, args=ends, daemon=True).start()

    def carry(self, source, target):
        try:
            while data := source.recv(65536):
                while self.dead:
                    time.sleep(0.01)
                target.sendall(data)
            target.shutdown(socket.SHUT_WR)
        except OSError:
            pass


def test_a_dead_connection_stops_it_and_comes_back(running, visit):
    robot = (server := running()).robot
    wire = Wire(server.port)
    page = visit(wire.url)
    start_driving(page)
    page.keyboard.down("w")
    wait_for(walks(robot))
    wire.dead = True
    assert wait_for(stands(robot)) < 0.8  # 0.3 s of silence, then it brakes
    expect(page.locator("#notice")).to_contain_text("No connection")
    page.wait_for_timeout(1500)

    wire.dead = False  # everything that was stuck arrives at once, too late to count
    expect(page.locator("#notice")).to_contain_text("Let go of the controls")
    assert stands(robot)()
    page.keyboard.up("w")
    page.wait_for_timeout(300)
    page.keyboard.down("w")
    wait_for(walks(robot))
    wire.listener.close()


def test_a_second_person_watches_and_takes_over(running, visit):
    robot = (server := running()).robot
    first = visit(server.url)
    start_driving(first)
    second = visit(server.url, **PHONE)
    expect(second.locator("#notice")).to_contain_text("Somebody else is driving")
    first.keyboard.down("w")
    wait_for(walks(robot))

    second.get_by_role("button", name="Take over").tap()
    wait_for(stands(robot))
    expect(first.locator("#notice")).to_contain_text("Somebody else took over")
    expect(second.locator("#main")).to_be_hidden()
    first.wait_for_timeout(300)
    assert stands(robot)()


def test_thumbs_on_a_phone(running, visit):
    robot = (server := running()).robot
    page = visit(server.url, **PHONE)
    page.get_by_role("button", name="Drive", exact=True).tap()
    expect(page.locator("#main")).to_be_hidden()
    touch = page.context.new_cdp_session(page)

    def fingers(kind, *points):
        points = [{"x": x, "y": y, "id": i} for i, (x, y) in enumerate(points)]
        touch.send("Input.dispatchTouchEvent", {"type": kind, "touchPoints": points})

    def middle(name):
        box = page.locator(name).bounding_box()
        return box["x"] + box["width"] / 2, box["y"] + box["height"] / 2

    (x, y), (look_x, look_y) = middle("#walk"), middle("#look")
    fingers("touchStart", (x, y), (look_x, look_y))
    fingers("touchMove", (x, y - 90), (look_x - 80, look_y))
    wait_for(lambda: robot.walk[0] > 0.27 and robot.head[1] > 0.5)
    fingers("touchMove", (x, y - 25), (look_x, look_y))
    wait_for(lambda: 0.02 < robot.walk[0] < 0.24)
    fingers("touchEnd")
    assert wait_for(stands(robot)) < 0.6


def test_a_game_controller(running, visit):
    robot = (server := running()).robot
    page = visit(server.url)
    page.evaluate(
        "window.pad = {connected: true, axes: [0, 0, 0, 0],"
        "  buttons: Array.from({length: 17}, () => ({pressed: false}))};"
        "navigator.getGamepads = () => [null, window.pad]"
    )

    def press(button):
        page.evaluate(f"pad.buttons[{button}].pressed = true")
        page.wait_for_timeout(100)
        page.evaluate(f"pad.buttons[{button}].pressed = false")
        page.wait_for_timeout(100)

    press(0)  # A
    expect(page.locator("#main")).to_be_hidden()
    page.evaluate("pad.axes = [0, -1, 1, 0]")
    wait_for(lambda: robot.walk[0] > 0.27 and robot.head[1] < -0.5)
    press(1)  # B
    wait_for(lambda: robot.held)
    page.evaluate("pad.axes = [0, 0, 0, 0]")
    press(0)
    wait_for(lambda: not robot.held)
    page.evaluate("pad.axes = [0.05, -0.08, 0, 0]")  # worn sticks don't quite centre
    page.wait_for_timeout(200)
    assert stands(robot)()


class Pushable(SimulatedRobot):
    """MuJoCo may only be touched from the robot's own thread, so pushes wait for a tick."""

    def __init__(self):
        super().__init__()
        self.pushes = queue.Queue()

    def tick(self):
        while not self.pushes.empty():
            self.duck.shove(**self.pushes.get())
        super().tick()


def test_drives_the_simulated_robot_through_a_fall(running, visit):
    server = running(Pushable())
    page = visit(server.url)
    wait_for(lambda: pictures(page) > 5, 20)
    expect(page.locator("#lamp")).to_have_text("Camera on")
    start_driving(page)
    page.keyboard.down("w")
    expect(page.locator("#doing")).to_have_text("Walking")

    server.robot.pushes.put({"sideways": 2.0})
    wait_for(lambda: page.locator("#doing").text_content() == "Fallen")  # not for long
    assert "He gets up by himself" in page.locator("#notice").text_content()
    expect(page.locator("#doing")).to_have_text("Getting up")
    expect(page.locator("#doing")).to_have_text("Standing", timeout=20_000)
    expect(page.locator("#notice")).to_contain_text("Let go of the controls")
    page.keyboard.up("w")
    page.wait_for_timeout(300)
    page.keyboard.down("w")  # not back, because it hasn't seen the floor there yet
    expect(page.locator("#doing")).to_have_text("Walking", timeout=10_000)
    assert {"hello", "drive", "watch", "ping", "take_control"} <= visit.said
    assert {"state", "video", "pong"} <= visit.said


def test_says_which_plug_came_off(running, visit, monkeypatch):
    monkeypatch.setattr(SimulatedRobot, "PULLED", (1.0, 1e9))
    page = visit(running(SimulatedRobot(pull="left knee")).url)
    expect(page.locator("#notice")).to_contain_text("Check the left knee plug", timeout=20_000)
    expect(page.locator("#doing")).to_have_text("Fallen")


def test_a_missing_neck_servo_stops_it_until_carry_on(running, visit, monkeypatch):
    monkeypatch.setattr(SimulatedRobot, "PULLED", (4.0, 1e9))
    page = visit(running(SimulatedRobot(pull="head turn servo")).url)
    start_driving(page)
    expect(page.locator("#notice")).to_contain_text("No answer from the head turn servo", timeout=20_000)
    expect(page.locator("#doing")).to_have_text("Standing")
    page.get_by_role("button", name="Carry on").click()
    page.wait_for_timeout(300)
    page.keyboard.down("w")
    expect(page.locator("#doing")).to_have_text("Walking", timeout=10_000)


class AtTheWall(SimulatedRobot):
    def put_back(self):
        stand_at(self.duck, 2.5, 0.4, 0.0)


def test_stands_when_a_wall_is_in_its_way_and_says_so(running, visit):
    page = visit(running(AtTheWall()).url)
    start_driving(page)
    page.keyboard.down("w")
    expect(page.locator("#notice")).to_contain_text("Something is in his way", timeout=30_000)
    expect(page.locator("#doing")).to_have_text("Standing")
    page.keyboard.up("w")
    page.keyboard.down("s")
    expect(page.locator("#doing")).to_have_text("Walking", timeout=10_000)
    expect(page.locator("#notice")).not_to_contain_text("in his way", timeout=10_000)


def test_stops_at_the_edge_of_a_table_and_says_why(running, visit):
    server = running(SimulatedRobot(on_table=True))
    page = visit(server.url)
    start_driving(page)
    anyway = page.get_by_role("button", name="Walk on anyway")
    page.keyboard.down("w")
    expect(page.locator("#notice")).to_contain_text("looks at the floor")
    expect(page.locator("#notice")).to_contain_text("The floor ends there", timeout=15_000)
    expect(page.locator("#speed")).to_have_text("0.00 m/s", timeout=10_000)
    assert server.robot.duck.position[2] > 0.8  # still up there
    anyway.click()
    wait_for(lambda: "walk_on" in visit.said)
    wait_for(lambda: server.robot.duck.position[2] < 0.6, 15)  # that is what it asked for


def test_he_wanders_until_somebody_moves_a_stick(running, visit):
    server = running(SimulatedRobot())
    page = visit(server.url)
    button = page.locator("#wander")
    expect(button).to_be_hidden()  # only the driver can say so
    start_driving(page)
    page.locator("#minutes").select_option("20")
    button.click()
    expect(button).to_have_text("Wandering, 20 min")
    expect(page.locator("#notice")).to_contain_text("doesn't know where thick rugs are")
    expect(page.locator("#doing")).to_have_text("Walking", timeout=15_000)
    page.keyboard.down("s")
    expect(button).to_have_text("Wander")
    page.keyboard.up("s")
    expect(page.locator("#doing")).to_have_text("Standing")
    page.keyboard.press("r")
    expect(button).to_have_attribute("aria-pressed", "true")
    page.keyboard.press("Space")
    expect(page.locator("#notice")).to_contain_text("Stopped")
    assert not server.server.control.wandering


def test_the_driver_can_say_that_it_stands_on_a_table(running, visit):
    server = running(SimulatedRobot(on_table=True))
    page = visit(server.url)
    button = page.get_by_role("button", name="On a table")
    expect(button).to_be_hidden()  # only the driver can say so
    start_driving(page)
    button.click()
    expect(button).to_have_attribute("aria-pressed", "true")
    assert server.server.control.edges.on_table
    page.keyboard.press("t")
    expect(button).to_have_attribute("aria-pressed", "false")
    assert not server.server.control.edges.on_table


def test_the_headlamp(running, visit):
    server = running(SimulatedRobot())
    page = visit(server.url)
    button = page.get_by_role("button", name="Lamp")
    expect(button).to_be_hidden()
    start_driving(page)
    button.click()
    expect(button).to_have_attribute("aria-pressed", "true")
    assert server.robot.lamp
    page.keyboard.press("f")
    expect(button).to_have_attribute("aria-pressed", "false")
    assert not server.robot.lamp
