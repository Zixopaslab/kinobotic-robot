#include "kino/core/Logger.hpp"

#include <iostream>

namespace kino::core {

Logger::Logger(LogLevel defaultLevel) : defaultLevel_(defaultLevel) {}

void Logger::setDefaultLevel(LogLevel level) {
    std::lock_guard<std::mutex> lock(mutex_);
    defaultLevel_ = level;
}

void Logger::setLevel(const std::string& module, LogLevel level) {
    std::lock_guard<std::mutex> lock(mutex_);
    moduleLevels_[module] = level;
}

LogLevel Logger::level(const std::string& module) const {
    std::lock_guard<std::mutex> lock(mutex_);
    const auto configuredLevel = moduleLevels_.find(module);
    return configuredLevel == moduleLevels_.end() ? defaultLevel_ : configuredLevel->second;
}

void Logger::debug(const std::string& module, const std::string& message) const {
    log(LogLevel::Debug, module, message);
}

void Logger::info(const std::string& module, const std::string& message) const {
    log(LogLevel::Info, module, message);
}

void Logger::warning(const std::string& module, const std::string& message) const {
    log(LogLevel::Warning, module, message);
}

void Logger::error(const std::string& module, const std::string& message) const {
    log(LogLevel::Error, module, message);
}

void Logger::log(
    LogLevel messageLevel,
    const std::string& module,
    const std::string& message) const {
    std::lock_guard<std::mutex> lock(mutex_);

    const auto configuredLevel = moduleLevels_.find(module);
    const auto minimumLevel =
        configuredLevel == moduleLevels_.end() ? defaultLevel_ : configuredLevel->second;

    if (minimumLevel == LogLevel::Off || messageLevel < minimumLevel) {
        return;
    }

    std::clog << '[' << levelName(messageLevel) << "] [" << module << "] " << message << '\n';
}

const char* Logger::levelName(LogLevel level) {
    switch (level) {
        case LogLevel::Debug:
            return "DEBUG";
        case LogLevel::Info:
            return "INFO";
        case LogLevel::Warning:
            return "WARNING";
        case LogLevel::Error:
            return "ERROR";
        case LogLevel::Off:
            return "OFF";
    }

    return "UNKNOWN";
}

}  // namespace kino::core
