import Foundation
import InputDataUI
import InputTextView
import LoomSignalBridge
import PlatformServices
import SwiftSignalKit
import TelegramContext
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
        func id(_ namespace: EnginePeer.Id.Namespace) -> EnginePeer.Id { .init(namespace: namespace, id: ._internalFromInt64Value(5)) }
        let person = user(id(Namespaces.Peer.CloudUser), name: "Ada")
        let bot = makeChatTestUser(id: person.id, firstName: "Bot", botInfo: BotUserInfo(flags: [], inlinePlaceholder: nil))
        let secret = TelegramSecretChat(id: id(Namespaces.Peer.SecretChat), creationDate: 0, regularPeerId: person.id, accessHash: 0, role: .creator, embeddedState: .active, messageAutoremoveTimeout: nil)
        let group = TelegramGroup(id: id(Namespaces.Peer.CloudGroup), title: "Group", photo: [], participantCount: 2, role: .member, membership: .Member, flags: [], defaultBannedRights: nil, migrationReference: nil, creationDate: 0, version: 0)
        let chats: [(EngineRawPeer?, ChatMode, stars: Int64, offered: Bool)] = [
            (person, .history, 0, true),
            (person, .scheduled, 0, false),
            (person, .history, 10, false),
            (bot, .history, 0, false),
            (secret, .history, 0, false),
            (group, .history, 0, false),
            (forumChannel(3), .history, 0, false),
            (nil, .history, 0, false),
        ]
        for (peer, mode, stars, offered) in chats {
            try recording(mode: mode) { stage, _ in
                let peer = peer ?? self.user(stage.context.peerId, name: "Saved Messages")
                stage.panel.chatInteraction.update { $0.updatingHeader { $0.peer = peer }.withUpdatedSendPaidMessageStars(StarsAmount(value: stars, nanos: 0)) }
                stage.panel.dragged(dx: 0, dy: 120)
                stage.panel.toggleViewOnce()
                XCTAssertEqual(stage.recorder.isOneTime, offered, "\(peer.displayTitle), \(mode), \(stars) stars")
            }
        }
    }
}
