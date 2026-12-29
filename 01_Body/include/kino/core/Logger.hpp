#pragma once

#include <mutex>
#include <string>
#include <unordered_map>

namespace kino::core {

enum class LogLevel {
    Debug = 0,
    Info = 1,
    Warning = 2,
    Error = 3,
    Off = 4,
};

class Logger {
public:
    explicit Logger(LogLevel defaultLevel = LogLevel::Info);

    void setDefaultLevel(LogLevel level);
    void setLevel(const std::string& module, LogLevel level);
    LogLevel level(const std::string& module) const;

    void debug(const std::string& module, const std::string& message) const;
    void info(const std::string& module, const std::string& message) const;
    void warning(const std::string& module, const std::string& message) const;
    void error(const std::string& module, const std::string& message) const;

private:
    void log(LogLevel level, const std::string& module, const std::string& message) const;
    static const char* levelName(LogLevel level);

    mutable std::mutex mutex_;
    LogLevel defaultLevel_;
    std::unordered_map<std::string, LogLevel> moduleLevels_;
};

}  // namespace kino::core
