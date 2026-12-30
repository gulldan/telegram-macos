import Foundation
import PlatformServices

public final class StandInFilms: PlatformFilms, PlatformMediaDecoding {
    private let frames: [PlatformVideoFrame]
    public let composed = StandInScreen(), ordinary = StandInScreen()
    public private(set) var players: [StandInScreen] = []
    private lazy var films = PortableFilms(decoder: self, encoders: .init(picture: { _ in nil }, sound: { _ in nil }, sample: { _, _ in self }), makeVideoMedia: { _ in nil }, makeSurface: { self.give(self.composed) })
    public var mediaEditing: PlatformMediaEditing { films.mediaEditing }
    public var makeVideoMedia: (IsolatedBackend) -> PlatformVideoMedia? { films.makeVideoMedia }

    public init(frames: [PlatformVideoFrame] = []) { self.frames = frames }
    public func makeMediaPlayer() -> PlatformMediaPlayer { PortableMediaPlayer(surface: give(ordinary), open: { _, _, _, _ in nil }) }
    public func makeLoopingVideoPlayer(url: URL, range: PlatformMediaRange?) -> PlatformLoopingVideoPlayer { films.makeLoopingVideoPlayer(url: url, range: range) }
    public func makeVideoEditSession(url: URL) -> PlatformVideoEditSession? { nil }
    public func makeVideoFileExport(_ request: PlatformVideoFileExportRequest) -> PlatformVideoFileExport? { nil }
    public func contents(of url: URL) -> PlatformMediaContents? {
        guard let frame = frames.first, let start = PlatformVideoTime(ticks: 0, timescale: 10), let length = PlatformVideoTime(ticks: Int64(frames.count), timescale: 10) else { return nil }
        return PlatformMediaContents(duration: length, picture: .init(start: start, duration: length, size: CGSize(width: frame.width, height: frame.height), frameRate: 10))
    }
    public func openPictures(of url: URL) -> PlatformMediaPictureReader? { frames.isEmpty ? nil : StandInPictures(frames) }
    public func openSound(of url: URL, index: Int) -> PlatformMediaSoundReader? { nil }

    private func give(_ screen: StandInScreen) -> StandInScreen {
        players.append(screen)
        return screen
    }
}

private final class StandInPictures: PlatformMediaPictureReader {
    private let frames: [PlatformVideoFrame]
    private var next = 0

    init(_ frames: [PlatformVideoFrame]) { self.frames = frames }

    func seek(to time: PlatformVideoTime) -> Bool {
        next = max(0, Int(time.seconds * 10) - 1)
        return true
    }

    func read() -> PlatformMediaRead<PlatformMediaPicture> {
        guard next < frames.count else { return .ended }
        defer { next += 1 }
        return PlatformVideoTime(ticks: Int64(next), timescale: 10).map { .next(PlatformMediaPicture(frame: frames[next], time: $0)) } ?? .failed
    }
}
