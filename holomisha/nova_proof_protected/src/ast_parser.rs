//! Abstract Syntax Tree Parser for NOVA PROOF
//! 
//! UA: Парсер абстрактного синтаксичного дерева для NOVA PROOF
//! UA: Використовує tree-sitter для аналізу синтаксису різних мов програмування

use tree_sitter::{Parser, Language, Query, QueryCursor};
use std::collections::HashMap;

/// UA: Типи мов, що підтримуються
#[derive(Debug, Clone, PartialEq)]
pub enum SupportedLanguage {
    Rust,
    JavaScript,
    Python,
    Cpp,
    Go,
    Java,
}

impl SupportedLanguage {
    /// UA: Отримання мови tree-sitter для підтримуваної мови
    pub fn get_tree_sitter_language(&self) -> Language {
        match self {
            SupportedLanguage::Rust => tree_sitter_rust::language(),
            SupportedLanguage::JavaScript => tree_sitter_javascript::language(),
            SupportedLanguage::Python => tree_sitter_python::language(),
            SupportedLanguage::Cpp => tree_sitter_cpp::language(),
            SupportedLanguage::Go => tree_sitter_go::language(),
            SupportedLanguage::Java => tree_sitter_java::language(),
        }
    }
    
    /// UA: Визначення мови за розширенням файлу
    pub fn from_file_extension(ext: &str) -> Option<Self> {
        match ext.to_lowercase().as_str() {
            "rs" => Some(SupportedLanguage::Rust),
            "js" | "ts" | "jsx" | "tsx" => Some(SupportedLanguage::JavaScript),
            "py" => Some(SupportedLanguage::Python),
            "cpp" | "cxx" | "cc" | "c++" | "hpp" | "hxx" | "hh" | "h++" => Some(SupportedLanguage::Cpp),
            "go" => Some(SupportedLanguage::Go),
            "java" => Some(SupportedLanguage::Java),
            _ => None,
        }
    }
}

/// UA: Результат аналізу AST
#[derive(Debug, Clone)]
pub struct AstAnalysisResult {
    /// UA: Кількість функцій
    pub function_count: usize,
    
    /// UA: Кількість класів
    pub class_count: usize,
    
    /// UA: Кількість змінних
    pub variable_count: usize,
    
    /// UA: Кількість імпортів
    pub import_count: usize,
    
    /// UA: Кількість викликів функцій
    pub function_calls: Vec<String>,
    
    /// UA: Кількість можливих вразливостей
    pub potential_vulnerabilities: Vec<Vulnerability>,
    
    /// UA: Складність коду
    pub cyclomatic_complexity: usize,
    
    /// UA: Хеш AST для ідентифікації
    pub ast_hash: String,
}

/// UA: Потенційна вразливість
#[derive(Debug, Clone)]
pub struct Vulnerability {
    /// UA: Тип вразливості
    pub vulnerability_type: String,
    
    /// UA: Опис
    pub description: String,
    
    /// UA: Рівень серйозності
    pub severity: Severity,
    
    /// UA: Рядок у файлі
    pub line_number: usize,
    
    /// UA: Столбець у файлі
    pub column: usize,
}

/// UA: Рівень серйозності
#[derive(Debug, Clone)]
pub enum Severity {
    Low,
    Medium,
    High,
    Critical,
}

/// UA: Парсер AST
pub struct AstParser {
    /// UA: Мова для парсингу
    language: SupportedLanguage,
    
    /// UA: Tree-sitter парсер
    parser: Parser,
    
    /// UA: Запити для аналізу
    queries: HashMap<String, Query>,
}

impl AstParser {
    /// UA: Створення нового парсера для вказаної мови
    pub fn new(language: SupportedLanguage) -> Result<Self, Box<dyn std::error::Error>> {
        let mut parser = Parser::new();
        parser.set_language(language.get_tree_sitter_language())?;
        
        let mut queries = HashMap::new();
        
        // UA: Додавання запитів для аналізу різних елементів
        match language {
            SupportedLanguage::Rust => {
                // UA: Запит для функцій
                if let Ok(function_query) = Query::new(
                    language.get_tree_sitter_language(),
                    "(function_item) @function"
                ) {
                    queries.insert("functions".to_string(), function_query);
                }
                
                // UA: Запит для імпортів
                if let Ok(import_query) = Query::new(
                    language.get_tree_sitter_language(),
                    "(use_declaration) @import"
                ) {
                    queries.insert("imports".to_string(), import_query);
                }
            },
            SupportedLanguage::JavaScript => {
                // UA: Запит для функцій
                if let Ok(function_query) = Query::new(
                    language.get_tree_sitter_language(),
                    "(function_declaration) @function (arrow_function) @function (function_expression) @function"
                ) {
                    queries.insert("functions".to_string(), function_query);
                }
                
                // UA: Запит для імпортів
                if let Ok(import_query) = Query::new(
                    language.get_tree_sitter_language(),
                    "(import_statement) @import"
                ) {
                    queries.insert("imports".to_string(), import_query);
                }
            },
            SupportedLanguage::Python => {
                // UA: Запит для функцій
                if let Ok(function_query) = Query::new(
                    language.get_tree_sitter_language(),
                    "(function_definition) @function"
                ) {
                    queries.insert("functions".to_string(), function_query);
                }
                
                // UA: Запит для імпортів
                if let Ok(import_query) = Query::new(
                    language.get_tree_sitter_language(),
                    "(import_statement) @import (import_from_statement) @import"
                ) {
                    queries.insert("imports".to_string(), import_query);
                }
            },
            _ => {
                // UA: Для інших мов додаємо базові запити
                if let Ok(function_query) = Query::new(
                    language.get_tree_sitter_language(),
                    "(function_definition) @function"
                ) {
                    queries.insert("functions".to_string(), function_query);
                }
            }
        }
        
        Ok(Self {
            language,
            parser,
            queries,
        })
    }
    
    /// UA: Аналіз файлу та побудова AST
    pub fn parse_file(&mut self, file_path: &str) -> Result<AstAnalysisResult, Box<dyn std::error::Error>> {
        let source_code = std::fs::read_to_string(file_path)?;
        self.parse_source(&source_code)
    }
    
    /// UA: Аналіз вихідного коду
    pub fn parse_source(&mut self, source_code: &str) -> Result<AstAnalysisResult, Box<dyn std::error::Error>> {
        let tree = self.parser.parse(source_code, None).ok_or("Failed to parse source code")?;
        let root_node = tree.root_node();
        
        let mut analysis = AstAnalysisResult {
            function_count: 0,
            class_count: 0,
            variable_count: 0,
            import_count: 0,
            function_calls: Vec::new(),
            potential_vulnerabilities: Vec::new(),
            cyclomatic_complexity: 0,
            ast_hash: String::new(),
        };
        
        // UA: Підрахунок функцій
        if let Some(query) = self.queries.get("functions") {
            let mut cursor = QueryCursor::new();
            let matches = cursor.matches(query, root_node, source_code.as_bytes());
            analysis.function_count = matches.count();
        }
        
        // UA: Підрахунок імпортів
        if let Some(query) = self.queries.get("imports") {
            let mut cursor = QueryCursor::new();
            let matches = cursor.matches(query, root_node, source_code.as_bytes());
            analysis.import_count = matches.count();
        }
        
        // UA: Аналіз на наявність потенційних вразливостей
        self.analyze_vulnerabilities(&root_node, source_code, &mut analysis);
        
        // UA: Обчислення хешу AST
        use sha2::{Sha256, Digest};
        let mut hasher = Sha256::new();
        hasher.update(source_code.as_bytes());
        analysis.ast_hash = format!("{:x}", hasher.finalize());
        
        // UA: Обчислення приблизної складності
        analysis.cyclomatic_complexity = self.estimate_cyclomatic_complexity(&root_node, source_code);
        
        Ok(analysis)
    }
    
    /// UA: Аналіз на наявність вразливостей
    fn analyze_vulnerabilities(&self, _node: &tree_sitter::Node, source_code: &str, analysis: &mut AstAnalysisResult) {
        // UA: Це спрощений аналіз - у реальній реалізації буде глибший аналіз
        let _code = source_code.as_bytes();
        
        // UA: Пошук потенційних вразливостей залежно від мови
        match self.language {
            SupportedLanguage::JavaScript => {
                // UA: Перевірка на використання eval
                if source_code.contains("eval(") {
                    analysis.potential_vulnerabilities.push(Vulnerability {
                        vulnerability_type: "Code Injection".to_string(),
                        description: "Use of eval() function detected".to_string(),
                        severity: Severity::High,
                        line_number: source_code.lines().position(|line| line.contains("eval(")).unwrap_or(0) + 1,
                        column: 0,
                    });
                }
            },
            SupportedLanguage::Python => {
                // UA: Перевірка на використання exec або eval
                if source_code.contains("exec(") || source_code.contains("eval(") {
                    analysis.potential_vulnerabilities.push(Vulnerability {
                        vulnerability_type: "Code Injection".to_string(),
                        description: "Use of exec() or eval() function detected".to_string(),
                        severity: Severity::High,
                        line_number: source_code.lines().position(|line| line.contains("exec(") || line.contains("eval(")).unwrap_or(0) + 1,
                        column: 0,
                    });
                }
            },
            SupportedLanguage::Rust => {
                // UA: Перевірка на використання unsafe блоків
                if source_code.contains("unsafe ") {
                    analysis.potential_vulnerabilities.push(Vulnerability {
                        vulnerability_type: "Memory Safety".to_string(),
                        description: "Use of unsafe block detected".to_string(),
                        severity: Severity::Medium,
                        line_number: source_code.lines().position(|line| line.contains("unsafe ")).unwrap_or(0) + 1,
                        column: 0,
                    });
                }
            },
            _ => {}
        }
    }
    
    /// UA: Оцінка цикломатичної складності
    fn estimate_cyclomatic_complexity(&self, node: &tree_sitter::Node, source_code: &str) -> usize {
        let mut complexity = 1; // UA: Початкова складність = 1
        let code = source_code;
        
        // UA: Додавання за умовними операторами
        complexity += code.matches("if ").count();
        complexity += code.matches("else if").count();
        complexity += code.matches("elif ").count(); // UA: Для Python
        complexity += code.matches("while ").count();
        complexity += code.matches("for ").count();
        complexity += code.matches("match ").count(); // UA: Для Rust
        complexity += code.matches("switch ").count();
        
        // UA: Додавання за логічними операторами
        complexity += code.matches(" && ").count();
        complexity += code.matches(" || ").count();
        
        complexity
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_language_detection() {
        // UA: Тест визначення мови за розширенням
        assert_eq!(SupportedLanguage::from_file_extension("rs"), Some(SupportedLanguage::Rust));
        assert_eq!(SupportedLanguage::from_file_extension("js"), Some(SupportedLanguage::JavaScript));
        assert_eq!(SupportedLanguage::from_file_extension("py"), Some(SupportedLanguage::Python));
        assert_eq!(SupportedLanguage::from_file_extension("unknown"), None);
    }

    #[test]
    fn test_rust_ast_parsing() {
        // UA: Тест парсингу Rust коду
        let mut parser = AstParser::new(SupportedLanguage::Rust).unwrap();
        
        let source_code = r#"
            fn main() {
                println!("Hello, world!");
            }
            
            fn add(a: i32, b: i32) -> i32 {
                a + b
            }
        "#;
        
        let result = parser.parse_source(source_code).unwrap();
        
        assert!(result.function_count >= 2); // UA: Має бути принаймні 2 функції
        assert!(result.ast_hash.len() > 0); // UA: Хеш має бути згенерований
    }

    #[test]
    fn test_javascript_ast_parsing() {
        // UA: Тест парсингу JavaScript коду
        let mut parser = AstParser::new(SupportedLanguage::JavaScript).unwrap();
        
        let source_code = r#"
            function greet(name) {
                return "Hello, " + name;
            }
            
            const result = greet("World");
        "#;
        
        let result = parser.parse_source(source_code).unwrap();
        
        assert!(result.function_count >= 1); // UA: Має бути принаймні 1 функція
        assert!(result.ast_hash.len() > 0); // UA: Хеш має бути згенерований
    }
}