ThisBuild / scalaVersion := "2.13.14"
ThisBuild / version      := "1.0.0"
ThisBuild / organization := "com.aqoe"

lazy val root = (project in file("."))
  .settings(
    name := "aqoe-sdk-scala",
    libraryDependencies += "org.scalatest" %% "scalatest" % "3.2.19" % Test
  )
