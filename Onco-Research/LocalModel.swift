import Foundation
import FoundationModels

@main struct LocalModel {
    static func main() async {
        guard case .available = SystemLanguageModel.default.availability else {
            FileHandle.standardError.write(Data("Apple on-device model unavailable: \(SystemLanguageModel.default.availability)\n".utf8))
            exit(2)
        }
        do {
            let request = FileHandle.standardInput.readDataToEndOfFile()
            let content = try JSONDecoder().decode([String:String].self, from: request)
            let session = LanguageModelSession(instructions: content["system"] ?? "")
            let result = try await session.respond(to: content["prompt"] ?? "", options: GenerationOptions(temperature: 0))
            print(result.content)
        } catch {
            FileHandle.standardError.write(Data("\(error)\n".utf8))
            exit(1)
        }
    }
}
