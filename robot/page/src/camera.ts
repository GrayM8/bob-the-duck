// Shows the robot's camera, and notices when the picture stands still.
import type { ToRobot } from "./messages.ts";

const START_OVER = 8000; // ms without a new picture

export class Camera {
  private readonly video: HTMLVideoElement;
  private readonly send: (message: ToRobot) => void;
  private connection?: RTCPeerConnection;
  private pictures = 0;
  private newest = 0; // when the last new picture came
  private started = 0;
  private wanted = 0; // since when there should be a picture

  constructor(video: HTMLVideoElement, send: (message: ToRobot) => void) {
    this.video = video;
    // His camera's picture is wide, the simulated one's isn't.
    video.addEventListener("resize", () => {
      if (video.videoWidth) video.parentElement!.style.aspectRatio = `${video.videoWidth} / ${video.videoHeight}`;
    });
    this.send = send;
  }

  /** How long the picture has stood still in ms, or undefined if there is none yet. */
  get age(): number | undefined {
    return this.newest ? performance.now() - this.newest : undefined;
  }

  /** How long it has been trying in ms, if there is no picture yet. */
  get missing(): number | undefined {
    return this.connection && !this.newest ? performance.now() - this.wanted : undefined;
  }

  async start() {
    this.stop();
    this.wanted = performance.now();
    await this.connect();
  }

  private async connect() {
    this.connection?.close();
    this.started = performance.now();
    // No servers to help find a way: the robot is reached directly or not at all.
    const connection = (this.connection = new RTCPeerConnection({ iceServers: [] }));
    const { receiver } = connection.addTransceiver("video", { direction: "recvonly" });
    receiver.jitterBufferTarget = 0; // rather a stutter than a delay
    connection.ontrack = ({ track }) => {
      this.video.srcObject = new MediaStream([track]);
      this.play();
    };
    await connection.setLocalDescription(await connection.createOffer());
    if (connection === this.connection) {
      this.send({ type: "watch", sdp: connection.localDescription!.sdp });
    }
  }

  /** Phones that save power only start a video after a touch, so this may need calling again. */
  play() {
    this.video.play().catch(() => {});
  }

  async answer(sdp: string) {
    if (this.connection?.signalingState !== "have-local-offer") return;
    await this.connection.setRemoteDescription({ type: "answer", sdp });
  }

  stop() {
    this.connection?.close();
    this.connection = undefined;
    this.pictures = this.newest = 0;
  }

  /** Call this often. Starts over if no picture has come for a while. */
  check() {
    if (!this.connection) return;
    const now = performance.now();
    const pictures = this.video.getVideoPlaybackQuality().totalVideoFrames;
    if (pictures > this.pictures) this.newest = now;
    this.pictures = pictures;
    if (now - Math.max(this.newest, this.started) > START_OVER) this.connect();
  }
}
