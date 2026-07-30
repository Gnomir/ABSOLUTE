// swift-tools-version: 5.9
import PackageDescription

let package = Package(
    name: "Aqoe",
    products: [
        .library(name: "Aqoe", targets: ["Aqoe"]),
    ],
    targets: [
        .target(
            name: "Aqoe",
            path: "Sources/Aqoe"
        ),
        .testTarget(
            name: "AqoeTests",
            dependencies: ["Aqoe"],
            path: "Tests/AqoeTests"
        ),
    ]
)
