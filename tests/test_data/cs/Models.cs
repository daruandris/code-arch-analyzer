namespace MyCompany.Models; // File-scoped névtér!

// A delegált is egy osztályszintű típus
public delegate void LogHandler(string message);

public interface IEntity {
    int Id { get; } // Property az interfészben
}

// Rekord, ami implementálja az interfészt
public record User(int Id, string Name) : IEntity;

// Struktúra
public struct Point {
    public int X;
    public int Y;
}