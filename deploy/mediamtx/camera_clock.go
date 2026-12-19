package recorder

import (
	"time"

	"github.com/bluenviron/mediamtx/internal/unit"
)

// The recorder reader serializes all tracks. Each recording (including a new
// event on a long-lived pull) establishes a fresh common A/V reference.
type cameraEpoch struct {
	arrival time.Time
	pts     time.Duration
}

type cameraClock struct {
	arrival              time.Time
	raw, corrected, step int64
	skewSince            time.Time
	skewSign             int
}

// Do not change the unit shared with RTSP, HLS, WebRTC or other readers.
// Correct presentation time before H26x DTS extraction, never clamp ordinary
// negative PTS deltas (B frames), and keep AAC access units spaced by the codec.
func (t *formatFMP4Track) recordingTime(u *unit.Unit) (int64, time.Time) {
	if u.CameraArrival.IsZero() {
		return u.PTS, u.NTP
	}

	rate := int(t.clockRate)
	e := &t.f.cameraEpoch
	c := &t.cameraClock
	now := u.CameraArrival
	if e.arrival.IsZero() {
		e.arrival = now
		// The next-segment selector requires a non-negative clock, including
		// when a new event starts on an already reset RTP time base.
		e.pts = max(0, timestampToDuration(u.PTS, rate))
	}
	target := multiplyAndDivide(int64(e.pts+now.Sub(e.arrival)), int64(rate), int64(time.Second))
	// Half the muxer's one-second window leaves room for reordering and
	// interleaving. Keep the camera's native tick spacing inside the window.
	window := int64(rate) / 2
	pts := u.PTS
	if c.arrival.IsZero() {
		// A new event can start after the camera clocks already diverged.
		if pts < 0 || pts-target > window || target-pts > window {
			pts = target
		}
	} else {
		delta := u.PTS - c.raw
		elapsed := multiplyAndDivide(int64(now.Sub(c.arrival)), int64(rate), int64(time.Second))
		pts = c.corrected + delta
		switch {
		case (delta-elapsed > window && pts-target > window) || (delta < -window && target-pts > window):
			// A discontinuity of one RTP clock is not a real gap. Preserve a
			// real pause if the source also stopped sending for that period.
			step := c.step
			if step == 0 || elapsed > window {
				step = max(int64(1), elapsed)
			}
			pts = c.corrected + step
			c.skewSign = 0
		case delta > 0:
			if delta < window {
				c.step = delta
			}
			// Slow clock skew must persist, not just one network burst.
			// Slew at most 2% of a normal interval, never reverse it.
			sign := 0
			if pts-target > window/2 {
				sign = 1
			} else if target-pts > window/2 {
				sign = -1
			}
			if sign != c.skewSign {
				c.skewSince = now
				c.skewSign = sign
			} else if sign != 0 && now.Sub(c.skewSince) >= time.Second {
				if target-pts > window {
					// A genuine outage with a frozen sender clock. Network
					// bursts that catch up within one second never get here.
					pts = target
					c.skewSign = 0
				} else {
					pts -= int64(sign) * min(delta, window) / 50
				}
			}
		}
	}
	c.raw, c.corrected, c.arrival = u.PTS, pts, now
	return pts, e.arrival.Add(timestampToDuration(pts, rate) - e.pts)
}
