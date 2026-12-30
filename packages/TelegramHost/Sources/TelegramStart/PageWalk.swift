#if SAMPLE_ACCOUNT && !DEBUG
import Foundation
import InputDataUI
import LoomCore
import SwiftSignalKit
import TelegramContext
import TelegramCore
import TelegramEngineBackend

final class PageWalk {
    private static let step = 0.02, startSteps = 60, openSteps = 20, closeSteps = 6

    private struct Page {
        let id: String
        let state: [String: Value]
        let peer: EnginePeer.Id?
        let scrolls: Int
    }

    private var waiting: [Page]
    private var steps = 0, isStarted = false, isLoading = false, isOpen = false
    private unowned let start: StartApp
    private let scroll: (Float) -> Void

    init(_ list: String, start: StartApp, scroll: @escaping (Float) -> Void) {
        (self.start, self.scroll) = (start, scroll)
        waiting = list.split(separator: "\n").reversed().compactMap { line in
            guard case let .record(page)? = LoomJSON.decodeUTF8(Data(line.utf8), maxBytes: 1 << 16, maxNodes: 4096), let id = page["id"]?.asString else { return nil }
            var state: [String: Value] = [:]
            if case let .record(fields)? = page["state"] { for (name, value) in fields { state[name] = value } }
            return Page(id: id, state: state, peer: page["peer"].flatMap(EnginePeer.Id.init(loomArgument:)), scrolls: page["scrolls"]?.asInt ?? 12)
        }
        _ = Foundation.Timer.scheduledTimer(withTimeInterval: Self.step, repeats: true) { [unowned self] _ in advance() }
    }

    private func advance() {
        guard let context = start.context, !isLoading else { return }
        steps += 1
        guard isStarted else {
            if steps == Self.startSteps { (isStarted, steps) = (true, 0) }
            return
        }
        guard let page = waiting.last else { exit(0) }
        let down = Self.openSteps + page.scrolls, up = down + page.scrolls
        switch steps {
        case 1:
            guard let peer = page.peer else { return open(page, [:]) }
            isLoading = true
            _ = (context.engine.data.get(TelegramEngine.EngineData.Item.Peer.Peer(id: peer)) |> deliverOnMainQueue).start(next: { [weak self] in
                self?.isLoading = false
                self?.open(page, $0.map { ["peer": $0] } ?? [:])
            })
        case Self.openSteps + 1 ... down where isOpen: scroll(-90)
        case down + 1 ... up where isOpen: scroll(90)
        case up + Self.closeSteps: start.close()
        case up + 2 * Self.closeSteps:
            waiting.removeLast()
            (steps, isOpen) = (0, false)
        default: break
        }
    }

    private func open(_ page: Page, _ native: [String: Any]) {
        isOpen = start.show(page.id, state: page.state, native: native) != nil
        start.warn("page \(page.id) \(isOpen ? "opened" : "refused")")
    }
}
#endif
