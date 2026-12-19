package recorder

import (
	"testing"
	"time"

	"github.com/bluenviron/mediamtx/internal/unit"
)

func TestCameraRelativeClock(t *testing.T) {
	now := time.Now()
	for _, rate := range []int64{8000, 16000, 90000} {
		for _, jump := range []int64{-131072, 65536} {
			track := &formatFMP4Track{f: &formatFMP4{}, clockRate: uint32(rate)}
			for i := int64(0); i < 500; i++ {
				want := i * rate / 25
				raw := want
				if i >= 20 && i < 300 {
					raw += jump * rate / 1000
				}
				u := unit.Unit{PTS: raw, CameraArrival: now.Add(time.Duration(i)*40*time.Millisecond + time.Duration(i%3)*time.Millisecond)}
				pts, ntp := track.recordingTime(&u)
				if pts != want || u.PTS != raw || !ntp.Equal(now.Add(time.Duration(i)*40*time.Millisecond)) {
					t.Fatalf("rate=%d sample=%d pts=%d want=%d ntp=%v", rate, i, pts, want, ntp)
				}
			}
		}
	}
}

func TestCameraEventAlreadySkewed(t *testing.T) {
	now := time.Now()
	f := &formatFMP4{}
	v := &formatFMP4Track{f: f, clockRate: 90000}
	a := &formatFMP4Track{f: f, clockRate: 16000}
	v.recordingTime(&unit.Unit{PTS: 90000 * 25, CameraArrival: now})
	got, ts := a.recordingTime(&unit.Unit{PTS: 16000 * 500, CameraArrival: now.Add(40 * time.Millisecond)})
	if got != 16000*25+640 || !ts.Equal(now.Add(40*time.Millisecond)) {
		t.Fatal(got, ts)
	}
}

func TestCameraPreserveTimestamps(t *testing.T) {
	now := time.Now()
	track := &formatFMP4Track{f: &formatFMP4{}, clockRate: 90000}
	// Non-camera units, absolute time and always-available paths have no ingress marker.
	pts, ntp := track.recordingTime(&unit.Unit{PTS: 123, NTP: now})
	if pts != 123 || ntp != now || !track.cameraClock.arrival.IsZero() {
		t.Fatal("unexpected clock activation")
	}
	for i, raw := range []int64{0, 10800, 3600, 7200, 14400, 14400, 284400} {
		arrival := now.Add(time.Duration(i) * 40 * time.Millisecond)
		if i == 6 {
			arrival = arrival.Add(3 * time.Second)
		}
		pts, _ := track.recordingTime(&unit.Unit{PTS: raw, CameraArrival: arrival})
		if pts != raw {
			t.Fatalf("reorder or real gap changed %d to %d", raw, pts)
		}
	}
}

func TestCameraSlowSkew(t *testing.T) {
	now := time.Now()
	for _, sign := range []int64{-1, 1} {
		track := &formatFMP4Track{f: &formatFMP4{}, clockRate: 16000}
		var last int64
		for i := int64(0); i < 20000; i++ {
			want := i * 1024
			pts, _ := track.recordingTime(&unit.Unit{PTS: want + sign*i, CameraArrival: now.Add(time.Duration(i) * 64 * time.Millisecond)})
			if (i > 0 && pts <= last) || pts-want > 4800 || want-pts > 4800 {
				t.Fatal(i, pts, want)
			}
			last = pts
		}
	}
}
