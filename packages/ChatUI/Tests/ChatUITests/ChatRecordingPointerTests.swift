import SwiftSignalKit
import TelegramCore
import XCTest
@testable import ChatCore
@testable import ChatInputPanel
@testable import ChatUI
@testable import MediaRecorder

extension ChatHistoryMediaModeTests {
    func testAShortPressSendsOnceAndTheClosedRecorderHearsNothing() throws {
        try recording { stage, counts in
            try stage.point(at: 0)
            stage.recorder.levels.putNext(0)
            stage.settle()
            XCTAssertEqual(stage.level, 0)
            stage.recorder.levels.putNext(2)
            stage.settle()
            XCTAssertEqual(stage.level, 2)
            for _ in 0 ..< 2 {
                try stage.point(at: 0)
                stage.release()
            }
            XCTAssertEqual(counts().sent, 1)
            XCTAssertEqual(stage.recorder.stops, 1)
            stage.panel.animateOut {}
            stage.recorder.levels.putNext(4)
            stage.settle()
            XCTAssertEqual(stage.level, 2, "no microphone level reaches a dismissed recorder")
            stage.release()
            XCTAssertEqual(counts().sent, 1)
        }
    }

    func testReleasingAwayFromTheButtonDiscardsUntilTheRecordingIsLocked() throws {
        try recording { stage, counts in
            try stage.point(at: 160)
            stage.release()
            XCTAssertTrue(stage.recorder.isCancelled)
            XCTAssertEqual(counts().sent, 0)
            XCTAssertEqual(counts().cleared, 1)
        }
        try recording { stage, counts in
            try stage.point(at: 160)
            stage.panel.dragged(dx: 0, dy: 60)
            XCTAssertFalse(stage.recorder.isCancelled)
            stage.panel.dragged(dx: 0, dy: 120)
            stage.settle()
            stage.release()
            XCTAssertFalse(stage.recorder.isCancelled, "a locked recording survives the release")
            XCTAssertEqual(counts().sent, 0)
        }
    }

    func testOnlyAMessageToAPersonIsOfferedAsViewOnce() throws {
        let person = user(.init(namespace: Namespaces.Peer.CloudUser, id: ._internalFromInt64Value(5)), name: "Ada")
        for (peer, mode, stars, isOffered) in [(person, .history, 0, true), (person, .scheduled, 0, false), (person, .history, 10, false), (forumChannel(3), .history, 0, false)] as [(EngineRawPeer, ChatMode, Int64, Bool)] {
            try recording(mode: mode) { stage, _ in
                stage.panel.chatInteraction.update { $0.updatingHeader { $0.peer = peer }.withUpdatedSendPaidMessageStars(StarsAmount(value: stars, nanos: 0)) }
                stage.panel.dragged(dx: 0, dy: 120)
                stage.panel.toggleViewOnce()
                XCTAssertEqual(stage.recorder.isOneTime, isOffered, "\(peer.displayTitle), \(mode), \(stars) stars")
            }
        }
    }
}
